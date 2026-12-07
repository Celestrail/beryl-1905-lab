"""Proper 195 port survey from Beryl (visible curl errors) + what it actually is.
 [1] curl probes 80/443/8080/8443 with stderr visible + exit codes
 [2] 195 hostname/vendor fingerprint from Beryl: DHCP lease + netbios/SMB? (Nokia app? GL web?)
 [3] B-side readiness snapshot: onbd_code, i1905d TX invites running, wpslist
 => then the only remaining trigger is physical (button hold / power cycle) on 195.
"""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [1] port probes from Beryl ==")
for port in (80, 443, 8080, 8443):
    r = bsh("timeout 6 curl -s -o /dev/null -w '%{http_code}' http://192.168.8.195:" + str(port) + "/ ; echo rc=$?", t=15)
    print("  :" + str(port) + " -> " + (r or "(no output: connection failed/hung)"))
    r2 = bsh("timeout 6 curl -sk -o /dev/null -w '%{http_code}' https://192.168.8.195:" + str(port) + "/ ; echo rc=$?", t=15)
    print("  :" + str(port) + " https -> " + (r2 or "(no output: connection failed/hung)"))

print("== [2] 195 identity from Beryl side ==")
print("lease:", bsh("grep -a 'e0:1f:2b' /tmp/dhcp.leases"))
print("ARP  :", bsh("cat /proc/net/arp | grep -i e01f2b"))
# try to see what 195 announces: SNMP-like is out; just ping + check if it has a mDNS name
print("ping :", bsh("ping -c 1 -W 1 192.168.8.195 | tail -2"))

print("== [3] Beryl readiness snapshot ==")
print("i1905d pid:", bsh("pidof i1905d"), "| gl-mesh pid:", bsh("pidof gl-mesh"))
print("code:", bsh("ubus call gl-mesh get_onbd_code 2>/dev/null"))
print("scan status:", bsh("ubus call gl-mesh get_status 2>/dev/null | grep -aE 'onbd_scan|node_add'"))
print("wpslist:", bsh("ubus call gl-mesh get_wps_status 2>/dev/null | grep -aE 'mac|model|status|node_name' | head -12"))
print("recent i1905 TX invites (last 3):", bsh("grep -a 'TX src' /var/log/i1905d.log | tail -3"))
print("RX from beacons ever:", bsh("grep -ac 'RX src' /var/log/i1905d.log"))
b.close()
print("SURVEY DONE")
