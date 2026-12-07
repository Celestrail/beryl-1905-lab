"""TIME-SENSITIVE: 195 is OOB-ROOT @18.1 (fresh reset) = the JOINABLE zero-touch window.
DO NOT demote to AP_Bridge (non-joining). Instead: arm zero-touch + Beryl scan/add_nodes +
check wireless backhaul assoc. ~90s.
[1] 18.1 OOB: chk; zerotouch status (all *_onb fields); fire zerotouch onboarding start
[2] Beryl: gl-mesh up/crash, re-arm registrar, trigger_onbd_scan, add_nodes both MACs
[3] 2-min crash-guarded watch: i1905d RX types, gl-mesh 'adding agent'/'PRECONFIG-authorized'/
    'got valid', onbd_scan_status nodes, get_topology, Beryl backhaul BSS assoc (iw station)
[4] verdict + cabling/wireless answer
Reversible; re-block 195 on crash move."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
MACS = ["MAC_24", "MAC_17"]
def q(c, t=60):
    b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()

print("== [1] 195 OOB @18.1 zero-touch arm ==")
w=Beacon2("192.168.18.1","admin",PW); d=w.login()
if not (isinstance(d,dict) and "sid" in d):
    print("18.1 OOB login FAILED:", str(d)[:140])
    print("   -> OOB window may have lapsed (or 195 already moved to 8.x). Re-check which subnet 195 is on.")
    sys.exit(0)
chk=w.get("login_app.cgi?chk")
wm=w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ms=w.get("mesh_status_web_app.cgi")
print("195 OOB: serial=%s onboard=%s gwstatus=%s workMode=%s"%(chk.get("gwsnum"),chk.get("onboard"),chk.get("gwstatus"),wm))
print("  root_info:", json.dumps(ms.get("root_info"))[:200])
zt={}
for ep in ["whw_zerotouchonb_status_app.cgi","zerotouch_status_web_app.cgi","onboarding_status_web_app.cgi"]:
    try:
        r=w.get(ep); zt[ep]=r
        print("  %s:"%ep, json.dumps(r)[:260])
    except Exception as e:
        print("  %s: %s"%(ep,str(e)[:50]))
# fire zero-touch onboarding start (the OOB joinable trigger)
fired=None
for ep in ["whw_zerotouchonb_app.cgi"]:
    for body in ["act=start&gmode=start","gmode=start","act=start","start=1"]:
        try:
            r=w.s.post(w.base+"/"+ep, data=("csrf_token=%s&%s"%(w.token,body)), timeout=15)
            t=r.text.strip()
            print("  zerotouch %-22s -> %d %s"%(body,r.status_code,t[:120]))
            if r.status_code==200 and "403" not in t and '"result":-1' not in t: fired=True; break
        except Exception as e:
            print("  zerotouch %-22s -> %s"%(body,str(e)[:50]))

print("\n== [2] Beryl re-arm + scan + add_nodes ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
ba0=int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print(q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1; ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1; "
        "ubus call gl-mesh status 2>/dev/null|grep -aA2 onbd_code|head -3").replace("\n"," ")[:120])
print("add_nodes:", q("ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -3" % ",".join('"%s"'%m for m in MACS))[:200])

print("\n== [3] 2-min crash-guarded watch + wireless backhaul ==")
IL=int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL=int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
adopted=False
for i in range(12):
    time.sleep(10)
    rx=q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b\\|ac:8f:a9' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c | tail -6"%IL)
    gl=q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|got valid|invalid format|authorized|associat' | tail -4"%GL)
    st=q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n"," ")
    topo="e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    iw=q("iw station 2>/dev/null | grep -aB4 -i 'e0:1f:2b' | head -6")
    ba=int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up="UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    print(" +%2ds: up=%s crash=%d scan=[%s] topo=%s"%(10*(i+1),up,ba,st[:55],topo))
    if rx: print("    i1905: "+rx.replace("\n"," | ")[:200])
    if iw:  print("    assoc: "+iw.replace("\n"," | ")[:200])
    if gl:  print("    gl-mesh: "+gl.replace("\n"," | ")[:200])
    IL=int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL=int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba>ba0 or not up:
        print("  !! crash/down -> RE-BLOCK"); q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked"); print(q("tail -5 /var/log/gl-mesh")); sys.exit("guard failed")
    if topo: adopted=True; print("  >>> 195 IN TOPOLOGY!"); break

print("\n== [4] verdict ==")
print("adopted=%s | zerotouch_fired=%s | Beryl crash %d->%d"%(adopted,fired,ba0,int(q("grep -ac 'bad argument #2' /var/log/gl-mesh") or "0")))
print("i1905d 195 total RX (all-time): %s"%q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log 2>/dev/null"))
print("WIRELESS: if 195 joins via 5G backhaul, its fronthail MAC associates to Beryl's backhaul BSS (bh-6Q1Nep3K0A / gl-mesh-bh-*). iw station above shows it.")
print("CABLE: if i1905d RX stays 0 -> 195's wired backhaul port must sit on Beryl's eth1 (wired-backhaul) iface, not a plain br-lan LAN port.")
print("DONE-OOB")


