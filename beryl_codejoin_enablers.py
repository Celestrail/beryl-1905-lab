"""READ-ONLY: get the two enablers for the WiFi code-join.
[1] Beryl's CNTR x25519 pubkey+salt (authoritative source)
[2] backhaul BSS (BSSID/SSID/PSK/channel) so we know where to inject the probe.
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

print("== [1] device-info.odl raw (authoritative keypair?) ==")
print(bsh("cat /etc/amx/device-info/device-info.odl 2>/dev/null | head -c 2000; echo; echo --strings--; strings /etc/amx/device-info/device-info.odl 2>/dev/null | head -40"))

print("\n== [1b] cntr keypair via gl-mesh ubus get_info / status ==")
print(bsh("ubus call gl-mesh get_info 2>&1 | head -c 1500"))
print("-- any 'pubkey'/'cntr_vies' in status --")
print(bsh("ubus call gl-mesh status 2>&1 | grep -aiE 'pub|key|salt|vie' | head"))

print("\n== [2] backhaul BSS details ==")
print("-- get_mesh_backhaul_info --")
print(bsh("ubus call gl-mesh config 2>&1 | grep -aiE 'bbss|backhaul|bssid|ssid|psk|chan|backhaul_mode|wired' | head -20"))
print("-- current rax3 (backhaul AP) bss + assoc --")
print(bsh("iw dev rax3 scan 2>/dev/null | grep -aiE 'SSID|BSSID|channel|signal' | head -12"))
print("-- gl-mesh bbss ifname via config --")
print(bsh("ubus call gl-mesh config 2>&1 | grep -aiE 'ifname|bbss|backhaul|bh_' | head"))
print("-- the bh SSID from earlier (bh-6Q1Nep3K0A) current state --")
print(bsh("iw dev rax3 interface 2>/dev/null | head; iw dev rax3 link 2>/dev/null"))

b.close()
print("\nDONE")
