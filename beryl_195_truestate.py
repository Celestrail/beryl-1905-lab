"""Reach 18.1 (OOB cable now on PC) with the QR-set creds; read 195's TRUE live state so we stop theorizing:
workMode, onboard, gwstatus/gwready, is_rgwSerialNo, root_info, beacon_detail, its own i1905 emit,
+ confirm Beryl still open (crash/precfg/guard). Then decide the one 195-side trigger.
No state change."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__"); SRN="ALCLB2A55934"
def q(c,t=40):
    b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()

W=None
for ip in ["192.168.18.1","192.168.8.195","192.168.8.199","192.168.8.227"]:
    try:
        w=Beacon2(ip,"admin",PW); d=w.login()
        if isinstance(d,dict) and "sid" in d and w.get("login_app.cgi?chk").get("gwsnum")==SRN:
            W=(ip,w); print("LIVE 195 admin @ %s" % ip); break
        print("%s: %s" % (ip, "open but serial=%s"%w.get("login_app.cgi?chk").get("gwsnum") if isinstance(d,dict) and "sid" in d else "no-session/timeout"))
    except Exception as e: print("%s: %s" % (ip, str(e)[:45]))
if not W:
    print("195 admin not reachable on candidates - is the OOB cable really on the PC Ethernet4 (18.4)?"); 
print("\n== 195 TRUE live state ==")
ip,w=W
chk=w.get("login_app.cgi?chk")
print("chk: serial=%s onboard=%s gwstatus=%s gwready=%s country=%s" % (
    chk.get("gwsnum"),chk.get("onboard"),chk.get("gwstatus"),chk.get("gwready"),str(chk.get("country"))[:10]))
ms=w.get("mesh_status_web_app.cgi")
print("workMode:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo"))[:160])
print("root_info:", json.dumps(ms.get("root_info"))[:200])
print("beacon_detail:", json.dumps(ms.get("beacon_detail"))[:240])
try: print("zerotouch status:", json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:240])
except Exception as e: print("zt status:", str(e)[:50])
print("\n== Beryl still open? ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
print("scan:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 140").replace("\n"," "))
print("195 i1905 RX total (whole log):", q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log"))
print("195 last i1905 line:", q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -1 | cut -c1-140") or "(none)")
print("DONE")

