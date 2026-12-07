# beryl-1905-lab

A public lab notebook for making a **GL.iNet Beryl AX (GL-MT3000) Wi-Fi mesh
do things the docs don't cover**: 1905.1 / BSSP / prplMesh mesh-control
reverse-engineering, Nokia Beacon 2 (HMD) interop via EasyMesh / BSGS, a
PC-spoofed L1 gateway that captures and replays the vendor web-app protocol,
WSC / PBC (zero-touch) adoption automation, and OpenWrt firmware / opkg
maintenance. Plus the PC-side helpers (scrcpy/DeX relay, ADB, Samba, phone
pool management).

Everything here is original tooling written against the author's own home
lab (192.168.8.x / 192.168.18.x). The scripts document the full
join / demote / re-adopt / factory-reset lifecycle for GL.iNet devices,
which the vendor does not expose through any public API.

> **For the community:** this is a working reference for OpenWrt ubus/uci
> maintenance scripts (paramiko SSH helper, 1905 TLVs, i1905d log
> forensics, WPS/PBC sequences) and for anyone reverse-engineering
> Nokia/HMD beacon web CGI. Reuse freely — [MIT license](LICENSE).

## Quick start

```bash
export GLPW='<your Beryl root password>'   # router SSH root password
python beryl_ssh.py                        # smoke-test SSH connectivity
```

`beryl_ssh.py` is the shared module: `BerylSSH().run(cmd)` returns
`(rc, out, err)`. All of the `beryl_*.py` / `pc_*.py` / `nokia_*.py`
scripts build on it — each is a self-contained step from a long debugging
session, kept as documentation. Run `python <script>` to read its
docstring first.

## Contents

- `beryl_ssh.py` — paramiko SSH helper (root login, OpenWrt 21.02 base).
- `beryl_*.py` — per-topic scripts: 193/195 adoption, 1905 demote,
  i1905 module probing, WSC/PBC, whitelist, ubus, WPS, factory reset,
  firmware flash, TLV writer, log forensics, …
- `pc_*.py` / `pc_*.ps1` — PC-spoofed L1 gateway + mDNS responder
  (fake Nokia beacon), BSGS frame builder, frida HTTP capture,
  phone/DeX/scrcpy helpers.
- `nokia_*.py` / `nokia_*.sh` — Nokia Beacon 2 (HMD) web-CGI and app
  capture tooling.
- `tools/` — reusable PC maintenance scripts (scrcpy/DeX relay, Samba,
  phone pool, ADB, capture shortcut creation).

## Secrets

Every credential is stripped and replaced with a placeholder. Set env vars
before running anything:

```
GLPW=...            Beryl SSH root password       (__GLPW__)
NOKIA_UI_PASS=...   193 web UI admin password     (__NOKIA_UI_PASS__)
WPA_KEY=...         PC hotspot WPA2 key           (__WPA_KEY__)
DECO_ACCOUNT=...    Deco cloud account            (__DECO_ACCOUNT__)
```

`beryl_ssh.py` already reads `GLPW` from the environment.

## Privacy notes (public copy)

- Credentials: stripped to placeholders (`__GLPW__`, `__NOKIA_UI_PASS__`,
  `__WPA_KEY__`, `__DECO_ACCOUNT__`, `__HB710_UI_PW__`, `__WIFI_KEY_195__`,
  `__PSK_1P__`, `__KY_193__`, …).
- Device MAC addresses: masked deterministically as `MAC_01..MAC_33`
  (originals are the author's own hardware — Beryl, Nokia Beacon 2,
  Deco/HB710, PC NICs, phone).
- Personal paths: `J:\Users\__USER__` / `C:\Users\__USER__` — replace with
  your own home directory to run anything.
- Lab IPs: kept as-is (private 192.168.x, non-routable; the lab layout is
  part of the documentation value of this repo).

## License

MIT — see [LICENSE](LICENSE).
