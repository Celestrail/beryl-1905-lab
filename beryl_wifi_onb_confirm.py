"""READ-ONLY: confirm onboarding is WiFi-backhaul-transported + grab authoritative
controller x25519 keypair + re-read live code. Decides the final injection method.
No frames, no writes."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] where gl-mesh persists its x25519 keypair ==")
print(bsh("ls -la /etc/amx/device-info/ 2>/dev/null; echo --; for f in /etc/amx/device-info/*; do echo \"### $f\"; head -c 400 \"$f\" 2>/dev/null | od -c | head -20; echo; done"))
print("-- search any file holding 32-byte x25519-ish keys / 'pubkey' near mesh --")
print(bsh("grep -rliE 'x25519|pubkey|cntr_vies|mesh_key' /etc /var/state /usr/share 2>/dev/null | grep -aviE 'gl-mesh.bak|\\.log|doc/' | head"))

print("\n== [2] backhaul / bbss radio state (WiFi onboarding transport) ==")
print(bsh("ip -o link 2>/dev/null | grep -aE 'ra0|rax0|rax3' | head"))
print(bsh("iw dev 2>/dev/null | grep -aE 'Interface|type' | head -12"))
print("-- backhaul BSS + current bss --")
print(bsh("iw dev rax3 link 2>/dev/null; iw dev ra0 link 2>/dev/null; iw dev rax3 scan flush 2>/dev/null | head -1"))
print("-- which ifname does gl-mesh use as bbss? (ubus devices/config) --")
print(bsh("ubus call gl-mesh config 2>&1 | grep -aiE 'bbss|backhaul|ifname|radio' | head"))

print("\n== [3] does trigger_onbd_scan do a WIFI scan? (controller strings near cntr_trigger_scan) ==")
print(bsh("strings -n 4 /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | grep -aniE 'scan_wifi|nl80211|bbss|backhaul|probe|iw |iwscan|assoc|link' | head -25"))

print("\n== [4] live onbd_code now ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))

b.close()
print("\nDONE")
