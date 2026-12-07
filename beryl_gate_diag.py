"""Decisive pre-patch diagnostic: which gate closes 195 + is 195's i1905 joiner live?
(A) GL scan status: cntr_get_scan_status / onbd_scan_status / pending candidates -> is e0:1f:2b a candidate?
(B) 195 i1905: is it emitting agent_scan VIEs? what OUI? (decode first bytes of vendor VIE payload)
(C) gl-mesh adopt lines + topology (current)
Read-only; gl-mesh stable under guard; 195 block state reported (do NOT change)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def q(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [0] state ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "BLOCK=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24') "
        "SKIPS=$(grep -ac SKIPPED /tmp/ffi_guard.log 2>/dev/null)"))

print("\n== [A] GL onboarding scan status (is 195 a candidate?) ==")
print("cntr_get_scan_status:", q("ubus call gl-mesh get_onboarding_status 2>/dev/null | head -c 500; "
        "echo '--- onbd methods ---'; ubus methods gl-mesh 2>/dev/null | grep -aiE 'onbd|scan|node|wps|add'", 40))
# try the onbd_scan_status method seen earlier
print("onbd_scan_status:", q("ubus call gl-mesh onbd_scan_status '{}' 2>&1 | head -c 400", 40))

print("\n== [B] 195 i1905 activity + OUI of its VIEs ==")
print("total 195 i1905 frames:", q("grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null"))
print("last 6 195 i1905 lines:")
print(q("grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | tail -6", 40))
# is i1905d RXing anything from 195 recently (last 60s)?
print("195 RX in last lines of i1905d.log:")
print(q("tail -40 /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'", 40))
# 195 lease / current presence
print("195 lease/arp:", q("grep -aiE 'e0:1f:2b' /tmp/.leases/dnsmasq.leases 2>/dev/null; "
        "ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b'; echo end", 40))

print("\n== [C] gl-mesh adopt lines + topology now ==")
print(q("grep -aiE 'adding agent|add nodes|PRECONFIG|on_pairing|SUCCESS|candidate|scan' /var/log/gl-mesh 2>/dev/null | tail -8"))
print("topology:", q("ubus call gl-mesh get_topology 2>/dev/null | head -c 300") or "(empty)")
b.close()
print("DONE-DIAG2")

