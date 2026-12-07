"""Patient: wait up to 3min for 195 OOB web back (post demote-reboot), confirm AP_Bridge,
fire zerotouch, watch Beryl adopt + i1905 crossing. Also check cabling reality on Beryl."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"
def q(c, t=60):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

# Beryl i1905 side: is 195's fronthail cabled to Beryl br-lan and emitting?
print("== Beryl cabling/i1905 reality ==")
print(q("ip neigh 2>/dev/null | grep -ai 'e0:1f:2b'; echo '---'; "
        "grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | tail -3 | cut -c1-120; echo '---RX total:'; "
        "grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log 2>/dev/null"))

print("\n== wait for 195 OOB web (up to 3min) ==")
w=None
deadline=time.time()+185
while time.time()<deadline:
    try:
        cand=Beacon2("192.168.18.1","admin",PW); d=cand.login()
        if isinstance(d,dict) and "sid" in d:
            chk=cand.get("login_app.cgi?chk")
            if chk.get("gwsnum")=="ALCLB2A55934": w=cand; break
            print("   18.1 serial=%s (not 195)"%chk.get("gwsnum")); break
    except Exception as e:
        time.sleep(8)
    else:
        time.sleep(8)
print("195 OOB web:", "UP" if w else "STILL DOWN after 3min")
if not w:
    print(">>> cabling check: 195's OOB port must connect to our PC Ethernet4 (18.4). Is 195 powered + its OOB/management cable on the PC?")
    print("    i1905 fronthail is a DIFFERENT port cabled into Beryl br-lan - confirm that cable is still in.")
    sys.exit(0)

chk=w.get("login_app.cgi?chk"); wm=w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ri=w.get("mesh_status_web_app.cgi").get("root_info")
print("195: onboard=%s workMode=%s root_info=%s"%(chk.get("onboard"),wm,json.dumps(ri)[:180]))
if (wm or "").upper() not in ("AP_BRIDGE","AP_BRIDGE/BEACON","BEACON") and "AP_Bridge" not in str(wm):
    print("still not AP_Bridge -> re-fire demote")
    r=w.s.post(w.base+"/whw_beacon_mode_app_web_app.cgi",data=("csrf_token=%s&act=setWorkMode&brEnable=1"%w.token),timeout=15)
    print("  demote->",r.status_code,r.text.strip()[:90]); time.sleep(10)

print("\n== zerotouch status + start ==")
try: print("status:",json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:300])
except Exception as e: print("status err:",str(e)[:70])
armed=False
for body in ["act=start&gmode=start","gmode=start","act=start"]:
    r2=w.s.post(w.base+"/whw_zerotouchonb_app.cgi",data=("csrf_token=%s&%s"%(w.token,body)),timeout=15)
    t=r2.text.strip(); print("  start %-22s -> %d %s"%(body,r2.status_code,t[:140]))
    if r2.status_code==200 and "403" not in t and '"result":-1' not in t: armed=True; break
print("zerotouch start accepted:",armed)
time.sleep(3)
try: print("status now:",json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:300])
except Exception as e: pass

print("\n== Beryl adopt watch 3min (crash-guarded) ==")
ba0=int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
IL=int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL=int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>/dev/null; echo scanned")
adopted=False
for i in range(18):
    time.sleep(10)
    rx=q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+' | sed 's/ mid.*//' | awk '{print $1,$3,$6,$7}' | sort | uniq -c | tail -8"%IL)
    wsc=int(q("awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009\\\\|0x000c'"%IL) or "0")
    gl=q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|got valid|invalid format|authorized' | tail -4"%GL)
    st=q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 220").replace("\n"," ")
    topo="e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba=int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up="UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    print("  +%2ds: up=%s crash=%d wsc_new=%d scan=[%s] topo=%s"%(10*(i+1),up,ba,wsc,st[:60],topo))
    if rx: print("      i1905: "+rx.replace("\n"," | ")[:220])
    if gl: print("      gl-mesh: "+gl.replace("\n"," | ")[:220])
    IL=int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL=int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba>ba0 or not up:
        print("  !! crash/down -> RE-BLOCK"); q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard failed")
    if topo: adopted=True; print("  >>> 195 IN TOPOLOGY!"); break

print("\n== 195 self-view ==")
try:
    ms=w.get("mesh_status_web_app.cgi"); ri2=ms.get("root_info"); bd=ms.get("beacon_detail")
    print("root_info:",json.dumps(ri2)[:300])
    print("lists Beryl:",BERYL_SRN in json.dumps(ri2) or BERYL_SRN in json.dumps(bd))
    print("zerotouch:",json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:240])
except Exception as e: print("195 re-read:",str(e)[:70])
print("\nadopted=%s | crash %d->%d"%(adopted,ba0,int(q("grep -ac 'bad argument #2' /var/log/gl-mesh") or "0")))
print("DONE")


