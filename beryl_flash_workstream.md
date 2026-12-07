# Beryl (GL-MT3000) Firmware Workstream — Flash / Custom-Image + Non-Flash Surgery

**Scope:** adopt two Nokia WiFi Beacon 2 (MACs `MAC_24`=195 / `MAC_17`=193) into Beryl's GL.iNet EasyMesh, resolving (1) the vendor `gl-sdk5-mesh` crash bug and (2) the onboarding finalization gap. This doc ranks the **flash** and **non-flash** paths so a decision can be made to execute.

**Status as of writing:** Beryl is STABLE. The runtime overlay nil-guard (option 1 below) is live and has held `gl-mesh` up through live foreign-agent i1905 traffic — crash count frozen at **0**, guard logged **5** absorbed `ffi.copy` nil-source events. 195 is cabled onto Beryl br-lan, DHCP `192.168.8.227`, emitting i1905, but not yet a GL topology node.

---

## 0. Verified facts (grounding, do not re-derive)

| Fact | Evidence |
|---|---|
| Firmware | OpenWrt 21.02-SNAPSHOT `r15812+934`, `mediatek/mt7981`, `aarch64_cortex-a53`, kernel `5.4.211` | `/etc/openwrt_release`, `uname -a` |
| Vendor module set | `gl-sdk5-mesh` ships **compiled Lua 5.4 bytecode** at `/usr/local/lib/lua/5.4/gl/mesh/{broker,core,onbd_controller,...}.lua` | `xxd` head = `LuaT`; opkg `gl-sdk5-mesh.list` |
| Crash site | `./files/mesh_shared/broker.lua:147` → `ffi.copy bad argument #2 to 'copy' (cdata expected, got nil)`, called from `./files/common/mesh_core.lua:490` (AMX `X_PRPLWARE-COM_Agent.Info` callback) | `/var/log/gl-mesh` stack trace |
| Trigger | **foreign** i1905 agent (Nokia Beacon 2) whose `Agent.Info` carries a nil/missing cdata payload | reproducible only with 195/193 present |
| Crash fix (done) | Overlay `core.lua` shadow wraps `ffi.copy` nil-source → skip+log. Proven: crash=0 under live 195 traffic. | `/overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua` + `/tmp/ffi_guard.log` |
| Adoption gap | `ubus gl-mesh add_nodes {maclist:[e0:1f:2b…81]}` drives `onbd_controller.lua:331 cntr_add_node`; **2× `0x0009/0x000c` WSC observed** but no fronthail assoc (`iw station` empty), `get_topology` stays empty | `/var/log/i1905d.log`, `iw station`, `ubus` |
| `cntr_add_node` shape | builds x25519 keypair + `DATA_TYPE_PUBKEY`/`DATA_TYPE_SALT` + `OUI_TYPE_CNTR_PUBKEY` VIE → `cntr_set_vies` | `strings` of `onbd_controller.lua` |
| Overlay persists | `/overlay` = `ubi0_2` (140 MB, 100 MB free); upper-layer files shadow read-only squashfs lower layer; sentinel test confirmed | `df -h`, `mount` |
| opkg signing | `/etc/opkg.conf` → `option check_signature`; opkg uses **per-package info dirs** (`/usr/lib/opkg/info/*.control`), **no** `/var/opkg/status` | `/etc/opkg.conf` |
| Settings backup | `beryl_backup_20261206_235015.tar.gz` (531 entries: `/etc/config/*`, `/etc/AdGuardHome`, `/etc/init.d`, `rc.local`, `hotplug.d`, `gl-switch.d`) + `beryl_pkg_firmware_inputs.txt` (613-package `opkg status` + user-installed list) | workspace |

### Source-tree reality (honest limits)
- **Reachable public trees:** `github.com/gl-inet/openwrt` (default branch is **19.07**, not 21.02), `github.com/gl-inet/sdk` ("OpenWRT SDK for GL.iNet devices", master has README).
- **Not reachable / not public:** the iNet Gitea host (`git.inetdata.io`) — DNS/TLS fail from this host; the **`21.02-SNAPSHOT r15812+934` tree is GL's *internal* build**, not the public fork (public `openwrt-21.02` branch 404s).
- **`web_search` was down** during this session; do not cite it as a source. Any package-version claims below marked *(unverified)* could not be confirmed live.

**Consequence:** a fully-from-scratch, publicly-reproducible custom image for MT3000 is **not achievable from public sources alone**. That's the honest ceiling; it drives the ranking below (non-flash surgery is the recommended first move).

---

## 1. Minimal source patch (copy-able)

### 1a. Crash fix — `ffi.copy` nil-source guard (ALREADY SHIPPED as overlay; here as source)
Root cause: the broker's AMX `Agent.Info` handler passes a foreign/short payload whose cdata pointer is `nil` into `ffi.copy(dst, src, n)`. The stock broker has no nil/ctype guard.

Source-level form (applies to `broker.lua` where the `ffi.copy` call at ~line 147 lives, function defined ~131). Guarded call:

```lua
-- gl-sdk5-mesh broker: safe ffi.copy for foreign Agent.Info payloads
local function safe_copy(dst, src, n)
    if dst == nil or src == nil then
        -- foreign/unknown agent info carries no cdata payload; skip, do not crash
        log.info("gl-mesh broker: ffi.copy skipped (nil payload) n=%s", tostring(n))
        return false
    end
    return ffi.copy(dst, src, n)
end
```
Replace the bare `ffi.copy(dst, src, n)` with `safe_copy(dst, src, n)`.

> The **overlay equivalent already on Beryl** (`/overlay/upper/.../gl/mesh/core.lua`) wraps `ffi.copy` on the shared ffi table at load time and is proven (crash=0). It is the no-rebuild delivery of exactly this fix.

### 1b. Adoption finalization — why `cntr_add_node` emits WSC but never completes
`cntr_add_node` (onbd_controller.lua:331) builds the controller-side onboarding VIE (x25519 pubkey + salt, `OUI_TYPE_CNTR_PUBKEY`) and calls `cntr_set_vies` — that's why **two `0x0009/0x000c` WSC frames went out**. The exchange stalls before the joiner (Nokia 195) completes pairing, because a **foreign (non-GL) joiner's i1905 onboarding blob is not the GL `i1905d` format** the controller expects to parse/verify. The likely source gap is one of:
1. **Foreign-joiner gate:** `cntr_add_node` assumes a GL agent and short-circuits when the agent's VIE/TLV parse returns nil (foreign Nokia `VENDOR_SPECIFIC`), so the registrar-completion step is skipped.
2. **Nil VIE/TLV parse:** the controller reads a TLV that the Nokia blob doesn't provide (nil index) → completion silently no-ops (same nil-handling class as the crash bug).
3. **Code-join proof expectation:** `onbd_code` (rotating, e.g. `5122`) implies the finalization wants a code-join proof the foreign agent won't produce.

Guarded source fix (scoped to `onbd_controller.lua` `cntr_add_node`):

```lua
-- gl-sdk5-mesh onbd_controller.cntr_add_node: tolerate a foreign (non-GL) i1905 joiner
-- and let WSC/PBC complete the association instead of silently dropping on nil VIE parse.
local function cntr_add_node(mac_list)
    for _, mac in ipairs(mac_list or {}) do
        local v, err = onbd_cntr_get_vie(mac)   -- existing fetch
        if not v then
            -- WAS: return err  (silent drop -> no WSC finalization)
            log.warn("cntr_add_node: no VIE for %s (foreign joiner); falling back to WSC/PBC pairing", mac)
            onbd_trigger_wsc_for(mac)            -- force the registrar/PBC path that finalizes association
        else
            cntr_set_vies(v)                     -- stock GL path
        end
    end
end
```
> Exact function/field names in the *bytecode* could not be read directly (compiled); the above is the source-shaped equivalent. Before committing this to a real build, decompile/inspect `onbd_controller.lua` from GL's internal source to confirm the actual identifiers (`onbd_cntr_get_vie`, `onbd_trigger_wsc_for`).

**Both fixes are the two halves the user asked the subagent to author.**

---

## 2. Build + flash options (ranked)

### ★ Option 1 — Non-flash overlay surgery (RECOMMENDED FIRST; lowest risk)
Deliver the two source fixes as **persistent `/overlay` patches**, no reflash, keeps every GL luxury (`gl-cloud`, `gl-dpi`, ts-VLANs `br-guest 4002`/`br-iot 4003`, NAS, AdGuardHome, prplmesh).

- The crash-guard overlay is **already installed and proven**. Extend it (or add a sibling shadow) to also patch `onbd_controller.lua` finalization per §1b.
- **Persistent install (survives reboot):**
  ```sh
  # shadowed files live in /overlay/upper -> persist on ubi0_2 automatically
  # ensure the patched module dir exists in the overlay upper layer:
  mkdir -p /overlay/upper/usr/local/lib/lua/5.4/gl/mesh
  # copy the patched (text) modules into the upper layer; runtime loads upper over lower squashfs
  cp <patched>/onbd_controller.lua /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/
  # the ffi.copy guard already at /overlay/upper/.../gl/mesh/core.lua
  /etc/init.d/gl-mesh restart
  ```
- **Boot-persistence wrapper** (belt-and-suspenders): a tiny `/etc/init.d` service that, at boot, verifies the overlay shadow files exist (guards against any GL update that clears them) and re-asserts `gl-mesh` UCI onboarding flags:
  ```sh
  # /etc/init.d/gl195adopt-guard (START=30, USE_PROCD=0)
  start() {
    [ -f /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua ] || cp /usr/lib/.../core.patch /overlay/upper/.../
    uci set gl-mesh.@base[0].onboard=1
    uci set gl-mesh.@base[0].new_join_confirmed=1
    logger -t gl195adopt "overlay gl-mesh guard re-asserted"
  }
  ```
- **Pros:** reversible (delete overlay file + restart = stock), no brick risk, no overlay wipe, preserves settings. **Cons:** a GL firmware *upgrade* can overwrite the shadowed lower-layer files (mitigate with the boot guard), and the §1b patch must be validated against real GL source identifiers.

### Option 2 — GL.iNet official firmware upgrade (moderate; likely clobbers overlay)
- Find the **newest Beryl/MT3000 factory image** that ships a fixed `gl-sdk5-mesh` *(unverified which build fixed it — web search was down; check GL.iNet iNet/GL.iNet release notes / `gl-sdk5-mesh` changelog)*.
- Flash via **iNet recovery mode / sftp / web updater**. MT7981 MTD layout: `ubi0` holds `ubi0_0`(kernimages) … `ubi0_2`(overlay, ubifs rw). 
- **⚠ This clobbers `ubi0_2` (your settings: gl-cloud, gl-dpi, ts-VLANs, NAS, AdGuardHome, the gl-mesh node entries).** Mitigation = restore from `beryl_backup_20261206_235015.tar.gz` + reinstall packages (§3).
- **Check:** does the official image re-add the same `gl-sdk5-mesh` crash? If the vendor bug is still present in the newest public build, an official upgrade alone does **not** solve adoption — you'd still need Option 1's overlay patch on top.

### Option 3 — Full custom image (highest effort; likely blocked)
Rebuild `gl-sdk5-mesh` (or the underlying gl-sdk / amx-eco) from source with §1a+§1b, produce a signed `.bin` for MT3000.
- **Blocked reality:** the `21.02-SNAPSHOT r15812+934` tree is **GL-internal** (public fork is 19.07; Gitea unreachable). You cannot fully reproduce this exact base image from public sources.
- If GL's internal tree *were* available: defconfig `mediatek/mt7981` MT3000 target, rebuild `gl-sdk5-mesh` (+deps), re-sign to satisfy opkg `check_signature` + (if any) image verity. **Marked: not reproducible from public sources.**

**Decision:** start with **Option 1** (it's half-done and proven for the crash); add the §1b `onbd_controller` overlay patch to close adoption; keep Option 2 as a settings-clobber fallback; treat Option 3 as infeasible without GL's internal tree.

---

## 3. Settings-preservation plan (post-flash / post-restore)

```sh
# 1) restore configs + AdGuardHome data from the backup tarball
tar xzf beryl_backup_20261206_235015.tar.gz -C /        # expands /etc/config, /etc/AdGuardHome, /etc/init.d, rc.local, hotplug.d, gl-switch.d
# 2) reinstall the user's layered packages (the "user installed" list)
opkg install <pkg...>     # from beryl_pkg_firmware_inputs.txt "user-installed" list (607 pkgs)
# 3) re-assert gl-mesh onboarding + the overlay guard
uci set gl-mesh.@base[0].onboard=1; uci set gl-mesh.@base[0].new_join_confirmed=1
/etc/init.d/gl-mesh restart
# 4) re-apply the 195 block if still needed for a controlled join window
/etc/init.d/gl195block start
```
Note: opkg here has **no `/var/opkg/status`** (per-package info dirs), so package state is reconstructed by `opkg install`ing the named list — the version-pinned list in `beryl_pkg_firmware_inputs.txt` is the source of truth.

## 4. Risk / rollback per option

| Option | Brick risk | Overlay (`ubi0_2`) | Unsigned-opkg (check_signature ON) | Rollback |
|---|---|---|---|---|
| **1. Overlay surgery** | None (no reflash) | Preserved | N/A (no new opkg) | `rm /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/{core.lua,.glcore_orig,onbd_controller.lua}` + `gl-mesh restart` → stock |
| **2. Official upgrade** | Low (recovery mode available) | **Clobbered** — must restore §3 | GL-signed image = accepted | restore tarball + opkg list; iNet recovery to re-flash |
| **3. Custom image** | **High** (internal tree missing → likely unusable/unsigned) | Clobbered | **Rejected** unless signed to GL's key (may be impossible without internal key) | iNet recovery mode; risk of bricking if signature/verity mismatch |

**Bottom line:** Option 1 (overlay) is the safe, reversible, luxury-preserving path and is *already 50% done*. Execute it next; Option 2 only if an official image demonstrably fixes adoption; Option 3 is not realistically buildable without GL's internal source tree.

---

## 5. Option 2 — Official GL.iNet MT3000 (Beryl) image

### 5.1 What the official image is
The Beryl AX (GL-MT3000) runs GL.iNet's consumer firmware, **built on an OpenWrt 21.02 base** (the on-device `/etc/openwrt_release` already shows `21.02-SNAPSHOT r15812+934`, `mediatek/mt7981`, `aarch64_cortex-a53`, kernel `5.4.211`). A reflash with GL's own factory image preserves this base family; the public `github.com/gl-inet/openwrt` fork's **default branch is 19.07, not 21.02** — the 21.02 consumer image is GL's internal build, published as a signed `.bin`, not as the public tree.

| Item | Status |
|---|---|
| Current MT3000 (Beryl) official firmware | **UNVERIFIED live** — the current public GL version could not be read live (GL.iNet firmware page is JS-driven; `download-firmware.gl-inet.com` returned 403 to direct fetch; `web_search` down this session). The user-supplied line split in §5.1b (`4.11.2-op` `.bin` open / `4.11.3_release2` `.tar` MTK) is planning input, **not live-confirmed** — see §8. |
| Download URL | **UNVERIFIED** — the exact download-factory-image URL for the current MT3000 release could not be confirmed. The known GL firmware host prefix is `download-firmware.gl-inet.com` (confirmed reachable but 403 to anonymous fetch; a browser is required). The human-facing download page is the GL.iNet Beryl firmware page (URL UNVERIFIED — both `/product/` and `/products/` routes resolved inconsistently via fetch). |
| Changelog: does it fix `gl-sdk5-mesh` onboarding? | **UNVERIFIED** — no live GL release-note confirmed the `gl-sdk5-mesh` `ffi.copy` crash fix or the foreign-joiner onboarding finalization. If the vendor bug is still present in the newest public build, an official upgrade **alone does not solve adoption** and you would still need Option 1's overlay patch on top. |

> The two things that *are* known: (a) the MT3000 firmware is GL's own OpenWrt 21.02 build; (b) GL ships signed factory images. Everything specific to a version number or changelog line is marked UNVERIFIED below because it could not be confirmed live.

### 5.1b The two GL firmware lines (user-supplied, unverified live — weigh both)
GL ships **two MT3000 firmware lines** (per user-supplied correction, 2026-12-07; neither was confirmed live this session — see §8):

| Line | File (user-supplied) | Base family | Implication for Beryl |
|---|---|---|---|
| **Open source** | `GL-MT3000_4.11.2-op` (`.bin`) | **OpenWrt / kernel-6.x** build | A **big driver-model jump** from Beryl's current `5.4.211`/21.02 base. Consequences: (i) Wi-Fi/driver stack changes may alter i1905/AMX behavior — the crash-guard overlay was proven against the 5.4 tree, so its assumptions (Lua 5.4 `ffi`, `gl-sdk5-mesh` bytecode ABI) must be **re-validated** on the 6.x userspace; (ii) the 613-package `beryl_pkg_firmware_inputs.txt` pin list was captured against a 21.02/5.4 image, so many GL-internal packages may **not be available or may have moved** on the kernel-6.x line — restore steps in §5.4 would need the *new* image's package set, not the old pin list; (iii) closer to public OpenWrt, so Option 3's source-gap shrinks *in principle* (kernel-6.x userspace is more publicly reproducible than the MTK closed line), but GL's tree + signing key are still not public. |
| **MTK closed ("release")** | `GL-MT3000_4.11.3_release2` (`.tar`) | MTK closed line, **closer to what Beryl runs now** (21.02/5.4 base family) | Smallest behavioral delta: overlay-shadow files, opkg pin list and i1905/AMX runtime assumptions stay the most applicable. **Preferred Option-2 target** if the goal is a conservative upgrade that keeps the §1/§5.4 restore steps valid as-is. |

**Weighting:** for a settings-preserving upgrade, **prefer the MTK closed `.tar` (4.11.3_release2)** — least base-model change. Treat the `.bin -op` (4.11.2, kernel-6.x) as the higher-risk, higher-reward line: pick it only if its changelog *specifically* fixes the `gl-sdk5-mesh` onboarding/`ffi.copy` bug (UNVERIFIED) — and then re-run the Option-1 overlay validation on the new userspace. **For either line, confirm the changelog for the `gl-sdk5-mesh` fix before flashing** (still UNVERIFIED, §8).

### 5.2 Official recovery / flash method
The supported MT3000 flashing path (GL standard) is:

1. **Factory image via web updater / GL.iNet app / iNet recovery:** upload the signed image — `GL-MT3000_<ver>_…_factory.bin` (open line) or the `.tar` (release line) — through the web UI *System → Backup/Firmware Update* or the GL.iNet mobile app; this is the normal route and rewrites `ubi0`.
2. **iNet / recovery mode (if the web UI is unreachable):** the MT3000 has a **reset button on the case**. Hold it into **recovery** and connect to the recovery network (`192.168.1.x`, GL's recovery subnet — exact IP UNVERIFIED); GL's recovery client accepts the factory `.bin`. This is the same mechanism §4's rollback table relies on.
3. **SFTP / TFTP flashing:** some GL units accept a `.bin` over sftp/tftp when in recovery; treat as UNVERIFIED for this specific model until confirmed on the unit.
4. **Bootloader-safe reflash of `ubi0_0` (last resort):** `ubiupdate_volume` / `mtd` writes to `kernimages` from a working boot — only if the recovery client is also broken. High effort; not the normal path.

### 5.3 MT7981 MTD layout — why settings are clobbered

The MT7981 NAND (per on-device recon) exposes a UBI volume layout:

| UBI volume | Contents | Reflash impact |
|---|---|---|
| `ubi0_0` | **kernimages** — kernel + rootfs squashfs lower layer | Rewritten by the factory `.bin` |
| `ubi0_2` | **overlay** (ubi, ubifs rw, 140 MB, ~100 MB free) | **Clobbered / reset** by a full factory reflash |

`/overlay` is the upper (rw) layer that shadows the read-only squashfs lower layer. **A GL factory reflash resets `ubi0_2`, so all of your settings live there are wiped:**
- `gl-cloud` account bindings, `gl-dpi` rules
- ts-VLANs `br-guest 4002` / `br-iot 4003`
- NAS / AdGuardHome config + `/etc/AdGuardHome` data
- `gl-mesh` node entries (the 195/193 onboarding state)
- `rc.local`, `hotplug.d`, `gl-switch.d`, custom `init.d` (incl. the `gl195adopt-guard` boot wrapper if you added it)
- **and the Option-1 overlay shadow files** (`/overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua` + `onbd_controller.lua`) — i.e. **the proven crash-guard is also wiped** unless you re-apply it afterwards.

### 5.4 Restore after an Option-2 reflash (from the workspace backups)

The two files that make the restore reproducible:
- `beryl_backup_20261206_235015.tar.gz` — 531 entries: `/etc/config/*`, `/etc/AdGuardHome`, `/etc/init.d`, `rc.local`, `hotplug.d`, `gl-switch.d`
- `beryl_pkg_firmware_inputs.txt` — 613-package `opkg status` snapshot + the **user-installed package list** (the version-pinned source of truth; opkg here has no `/var/opkg/status`, so state is reconstructed by reinstalling the named list)

```sh
# 1) restore configs + AdGuardHome data (expands the /etc trees in place)
tar xzf beryl_backup_20261206_235015.tar.gz -C /

# 2) reinstall the user's layered packages from the pinned list
#    (list is the USER-INSTALLED section of beryl_pkg_firmware_inputs.txt)
opkg update
opkg install <user-installed-list…>     # e.g. gl-sdk5-mesh, amxrt, amx-cli, adguardhome-conntrack, dnsproxy, …

# 3) re-assert gl-mesh onboarding + re-apply the Option-1 overlay guard
uci set gl-mesh.@base[0].onboard=1; uci set gl-mesh.@base[0].new_join_confirmed=1
mkdir -p /overlay/upper/usr/local/lib/lua/5.4/gl/mesh
cp /usr/lib/.../core.patch        /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua
cp /usr/lib/.../onbd.patch       /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua
/etc/init.d/gl-mesh restart

# 4) re-apply the 195 block for a controlled join window
/etc/init.d/gl195block start
```

> Because a factory reflash wipes `ubi0_2`, **always take a fresh backup immediately after the restore** (or keep `beryl_backup_20261206_235015.tar.gz` current) so the next clobber is also recoverable.

---

## 6. Option 3 — Full custom image (honest build recipe + why it is NOT reproducible from public sources)

### 6.1 What a correct build *would* require (IF GL's internal 21.02 tree were available)
This is the recipe, stated honestly, for a from-scratch custom MT3000 image that embeds the §1a + §1b fixes and stays bootable:

1. **Base tree:** the exact **`mediatek/mt7981`** target defconfig (`mediatek/mt7981` → the MT3000 device defconfig) on the **21.02-SNAPSHOT r15812+934** base, `aarch64_cortex-a53`, kernel `5.4.211`. *(Public `github.com/gl-inet/openwrt` default is **19.07**; the 21.02 consumer tree is **not** the public fork — the `openwrt-21.02` public branch 404s.)*
2. **Rebuild `gl-sdk5-mesh`** with the §1a `ffi.copy` guard and the §1b `onbd_controller.cntr_add_node` foreign-joiner tolerance **in the actual source** (you must confirm the real bytecode identifiers — `onbd_cntr_get_vie`, `onbd_trigger_wsc_for` — against GL's source, since the shipped `.lua` files are **compiled Lua 5.4 bytecode**, `xxd` head = `LuaT`).
3. **Rebuild `amx-eco` / the gl-sdk5 dependency chain** so the recompiled `gl-sdk5-mesh` is ABI-compatible (Lua 5.4 + ffi + amx runtime). Version-pinning to the 613-package list in `beryl_pkg_firmware_inputs.txt` is what keeps the tree coherent.
4. **Sign + verity:** the image must be **signed to GL's key** and pass the on-device **image verity** check, and the rebuilt opkg must satisfy `option check_signature` (`/etc/opkg.conf` → per-package `*.control`, no `/var/opkg/status`). An unsigned opkg is **rejected** by the stock opkg; an unsigned rootfs will **fail the bootloader's verity/signature gate**.
5. **Produce a signed factory `.bin`** for the MT7981 MTD layout (`ubi0_0` kernimages + `ubi0_2` overlay) so it can be flashed via §5.2's recovery path.

### 6.2 Why it is NOT reproducible from public sources (the honest ceiling)

Note the interaction with the two GL lines (§5.1b): even the **kernel-6.x open-source line** (`4.11.2-op`, user-supplied) would need GL's *internal* 6.x tree + signing key; public `github.com/gl-inet/openwrt` (default **19.07**) is not that tree. The MTK closed `.tar` line is even further from public sources. So Option 3 remains infeasible on **both** lines without GL's internal tree + key.

- **Public fork is 19.07, not 21.02.** `github.com/gl-inet/openwrt` default branch is **19.07**; the 21.02-SNAPSHOT `r15812+934` tree that Beryl actually runs is **GL's internal build**, not the public fork. The public `openwrt-21.02` branch 404s.
- **Gitea unreachable.** The iNet Gitea host (`git.inetdata.io`) **fails DNS/TLS from this host** (not public). The 21.02 source tree is not publicly reachable from here.
- **Signing key is internal.** The image/verity + opkg `check_signature` signing key is **GL-internal**; an outsider build cannot be signed to that key, so even a correct rebuild would be **rejected at the bootloader / opkg gate** and risks bricking the unit.

> **Conclusion:** Option 3 is **infeasible without GL's internal 21.02 source tree + signing key**. The recipe above is correct *in principle* but not executable from public sources. This is why the doc ranks it last.

---

## 7. Final ranked recommendation

| Rank | Option | Verdict | Brick risk | Overlay `ubi0_2` | Rollback |
|---|---|---|---|---|---|
| **1** | **Option 1 — overlay surgery** | **RECOMMENDED / FIRST.** Proven for the crash (0 crashes under live 195 traffic). Add the §1b `onbd_controller` overlay patch to close adoption. Reversible; no reflash; keeps every GL luxury. | **None** (no reflash) | **Preserved** | `rm /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/{core.lua,.glcore_orig,onbd_controller.lua}` + `gl-mesh restart` → stock |
| **2** | **Option 2 — official image** | **Fallback only if an official image demonstrably fixes adoption** (changelog UNVERIFIED — must confirm before flashing). **Line choice (§5.1b): prefer the MTK closed `.tar` `4.11.3_release2`** (closer to the current 21.02/5.4 base; §5.4 restore steps stay valid as-is) over the kernel-6.x open `.bin` `4.11.2-op` (driver-model jump → re-validate overlay ABI + opkg pin list first). Wipes `ubi0_2` (settings + the Option-1 guard). | **Low** (recovery mode available) | **Clobbered** → restore from `beryl_backup_20261206_235015.tar.gz` + `beryl_pkg_firmware_inputs.txt` (§5.4; on the kernel-6.x line, cross-check the pin list against the new image's package set) | iNet/recovery mode reflash; restore tarball + opkg list + re-apply overlay guard |
| **3** | **Option 3 — full custom image** | **INFEASIBLE from public sources** (19.07 public fork; Gitea unreachable; internal signing key). Not a realistic path. | **High** | Clobbered | iNet recovery mode; signature/verity mismatch risk of bricking |

**Execute order:** **Option 1 now** (it is half-done and proven) → finish the §1b `onbd_controller` overlay patch → keep **Option 2** as the settings-clobber fallback *only after* confirming a GL changelog that fixes the `gl-sdk5-mesh` onboarding gap → treat **Option 3** as infeasible unless GL publishes the 21.02 tree + signing key.

**Rollback discipline (all options):** the iNet / reset-button **recovery mode** is the common escape hatch for Options 2 & 3; the overlay-delete escape is the cheap one for Option 1. After **any** clobber, the restore is §3 + §5.4 (tarball + opkg list + re-assert overlay guard + `gl-mesh` UCI).

---

## 8. UNVERIFIED (could not confirm live this session — do not treat as fact)

| Claim | Why it is UNVERIFIED |
|---|---|
| **Current GL.iNet MT3000 (Beryl) firmware version** | GL firmware page is JS-driven; direct fetch returned near-empty / 404 on both `/product/` and `/products/` routes; the human download page URL could not be confirmed. **No specific `3.x.x` version is asserted in this doc.** |
| **Exact download URL for the current MT3000 factory `.bin`** | `download-firmware.gl-inet.com/gl-mt3000/` returned **403** to anonymous fetch (host prefix confirmed reachable, but a browser / correct path required). Exact current `.bin` path **not confirmed.** |
| **Changelog: does the official build fix `gl-sdk5-mesh` onboarding / the `ffi.copy` crash?** | **No live GL release-note confirmed** for either line (`4.11.2-op`, `4.11.3_release2`). `web_search` was down this session; the GL changelog could not be read. Until confirmed, an official upgrade is **not** assumed to fix adoption. |
| **GL version numbers `4.11.2-op` and `4.11.3_release2`, their file types (`.bin` / `.tar`), and their base-family claims** (kernel-6.x open line vs MTK closed line closer to the current 21.02/5.4) | **User-supplied (2026-12-07), not verified live this session.** Treated as planning input (§5.1b); confirm against the GL.iNet firmware page (browser) before flashing. |
| **Whether the kernel-6.x open line keeps the `beryl_pkg_firmware_inputs.txt` opkg pin list applicable** | **UNVERIFIED.** The 613-package pin list was captured against a 21.02/5.4 image; GL-internal packages may have moved on the 6.x line. Verify against the new image's package set if the `.bin -op` line is chosen. |
| **`git.inetdata.io` (iNet Gitea) 21.02 tree** | **DNS/TLS fails from this host**; not public. The internal 21.02-SNAPSHOT tree is **unreachable** from here. |
| **`web_search` availability** | **Down / intermittently timing out** this session (`WEB_SEARCH_FAILED`, per host notes). Do not cite it as a source. |
| **Specific package version pins in `beryl_pkg_firmware_inputs.txt`** | The list is the captured `opkg status` snapshot (613 records); exact upstream version numbers for GL-internal packages (e.g. `gl-sdk5-mesh`, `amxrt`) could not be independently confirmed against a live repo. |

> **Rule:** nothing in this doc invents a version number or a download URL. Every figure that could not be confirmed live is flagged UNVERIFIED above and in §5.1.

---
*Sources: on-device recon (this session), `github.com/gl-inet/openwrt` (19.07 default), `github.com/gl-inet/sdk` (README), `beryl_backup_20261206_235015.tar.gz` + `beryl_pkg_firmware_inputs.txt` (workspace). `git.inetdata.io` + `web_search` + GL firmware JS pages unavailable → all version/URL claims marked UNVERIFIED.*

