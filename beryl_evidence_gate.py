"""Evidence pull to locate the exact remaining gate after 195 reset (i1905 now flowing, 27 lines).
[1] full 195 i1905 census: count by type + direction + ifname; hexdump the VENDOR_SPECIFIC /
    agent-scan VIE payloads (are they GL-OUI parseable, or Nokia-foreign?)
[2] gl-mesh onboarding decision: last onbd/scan/candidate/PRECONFIG/authorized/invalid lines
[3] iw station: is 195 fronthail associated to a Beryl backhaul BSS?
[4] 195 reachability now: 18.1 (OOB root) vs 8.x (AP_Bridge) quick probes + workMode
[5] Beryl up/crash
Read-only."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"
def q(c, t=60):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [1] 195 i1905 census ==")
print(q("grep -a 'e0:1f:2b' /var/log/i1905d.log | grep -aoE '(RX|TX) src: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/ mid.*//; s/ flag.*//' | awk '{print $1,$2,$3,$10,$11}' | sort | uniq -c | sort -rn"))
print("-- last 6 raw 195 i1905 lines --")
print(q("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -6 | cut -c1-160"))
# hexdump the VENDOR_SPECIFIC payloads (agent-scan VIEs) - look for GL OUI 94 83 c4 vs Nokia OUI
print("-- VENDOR_SPECIFIC (0x0004) payload samples (look for OUI) --")
print(q("grep -a '0x0004' /var/log/i1905d.log | grep -a 'e0:1f:2b\\|94:83' | tail -3 | cut -c1-220"))

print("\n== [2] gl-mesh onboarding decision ==")
print(q("grep -aiE 'onboarding|scan|candidate|PRECONFIG|authorized|got valid|invalid format|agent scan|agen|foreign' /var/log/gl-mesh 2>/dev/null | tail -25 | cut -c1-150"))
print("onbd_scan_status:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 300"))

print("\n== [3] iw station: 195 fronthail assoc ==")
print(q("iw station 2>/dev/null | grep -aB4 -i 'e0:1f:2b' | head -12") or "(no 195 station)")
print("Beryl backhaul BSSes:", q("iw dev 2>/dev/null | grep -aE 'If (ra|rax)'; for r in ra0 rax0 rax3; do echo \"$r: $(iw dev $r scan 2>/dev/null | grep -aiE 'SSID: ' | head -3 | tr '\\n' ' ')\"; done | head"))

print("\n== [4] 195 reachability now ==")
import socket
def open443(ip, t=3):
    try:
        s=socket.socket(); s.settimeout(t); s.connect((ip,443)); s.close(); return True
    except Exception: return False
for ip in ["192.168.18.1","192.168.8.195","192.168.8.199","192.168.8.227"]:
    o=open443(ip)
    tag=""
    if o:
        try:
            w=Beacon2(ip,"admin",PW); dd=w.login()
            if isinstance(dd,dict) and "sid" in dd:
                sn=w.get("login_app.cgi?chk").get("gwsnum")
                tag=("  <<<195 workMode=%s onboard=%s"%(w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"), w.get("login_app.cgi?chk").get("onboard"))) if sn=="ALCLB2A55934" else "  serial=%s"%sn
        except Exception as e: tag="  (%s)"%str(e)[:40]
    print("  %-16s :443 %s%s"%(ip,"OPEN" if o else "closed",tag))

print("\n== [5] Beryl ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
print("DONE-EVIDENCE")


