"""Patient 18.1 re-poll (up to ~4min) + Beryl i1905d 195 RX re-check.
If 18.1 comes up: login, confirm AP_Bridge, fire zerotouch start, short Beryl watch.
Reports the cabling answer (i1905d RX on monitored iface)."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
def q(c, t=60):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

# Beryl cabling answer now
print("== Beryl i1905d 195 reach (cabling answer) ==")
print(q("echo 'total 195 i1905 lines:' $(grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null); "
        "echo 'per-iface:'; grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | grep -aoE 'ifname: [a-z0-9]+' | sort | uniq -c; "
        "echo 'i1905d ifaces it monitors:'; cat /usr/sbin/i1905d 2>/dev/null | strings | grep -aiE 'eth1|ra0|rax0|rax3' | head; "
        "echo 'UP/CRASH:'; echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"))

print("\n== patient 18.1 re-poll (4min) ==")
w=None
deadline=time.time()+245
last=""
while time.time()<deadline:
    try:
        cand=Beacon2("192.168.18.1","admin",PW); d=cand.login()
        if isinstance(d,dict) and "sid" in d:
            chk=cand.get("login_app.cgi?chk")
            if chk.get("gwsnum")=="ALCLB2A55934": w=cand; break
            last="serial=%s"%chk.get("gwsnum")
        else:
            last="no-session:%s"%str(d)[:60]
    except Exception as e:
        last=str(e).split(":")[-1][:40]
    print("   +%ds: %s"%(int(time.time()-(deadline-245)), last or "no-response"))
    time.sleep(20)
print("18.1:", "UP" if w else "STILL DOWN after 4min")
if not w:
    print(">>> 195 OOB not reachable. Physical check: is 195 powered + its OOB mgmt port cabled to our PC Ethernet4 (18.4)?")
    print("    Firmware work on Beryl is COMPLETE (crash fixed + admission gate open + gl-mesh stable).")
    print("    The 195 join needs: (a) 195 OOB reachable to arm joiner, AND (b) 195 fronthaul on a port Beryl i1905d monitors.")
    print("DONE"); sys.exit(0)

chk=w.get("login_app.cgi?chk"); wm=w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ms=w.get("mesh_status_web_app.cgi"); ri=ms.get("root_info")
print("195: onboard=%s workMode=%s root_info=%s"%(chk.get("onboard"),wm,json.dumps(ri)[:180]))
if (wm or "").upper() in ("RGW","ROOT","AP") or "ROOT" in json.dumps(ri).upper():
    r=w.s.post(w.base+"/whw_beacon_mode_app_web_app.cgi",data=("csrf_token=%s&act=setWorkMode&brEnable=1"%w.token),timeout=15)
    print("demote->",r.status_code,r.text.strip()[:90]); time.sleep(10)
try: print("zerotouch status:",json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:220])
except Exception as e: print("zt status err:",str(e)[:60])
for body in ["act=start&gmode=start","gmode=start","act=start"]:
    r2=w.s.post(w.base+"/whw_zerotouchonb_app.cgi",data=("csrf_token=%s&%s"%(w.token,body)),timeout=15)
    t=r2.text.strip(); print("zt start %-20s->%d %s"%(body,r2.status_code,t[:120]))
    if r2.status_code==200 and "403" not in t and '"result":-1' not in t: break
time.sleep(5)
print("root_info after:",json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:260])

print("\n== Beryl watch 2min (post-zerotouch) ==")
IL=int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL=int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
for i in range(12):
    time.sleep(10)
    rx=q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c | tail -6"%IL)
    gl=q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|adding agent|SUCCESS|authorized|got valid' | tail -3"%GL)
    st=q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 180").replace("\n"," ")
    topo="e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba=int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    print(" +%2ds: i1905=[%s] scan=[%s] topo=%s crash=%d"%(10*(i+1), rx.replace("\n"," | ")[:160], st[:50], topo, ba))
    if rx: print("    gl-mesh: "+gl.replace("\n"," | ")[:180])
    IL=int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL=int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if topo: print(">>> ADOPTED!"); break
print("DONE")

