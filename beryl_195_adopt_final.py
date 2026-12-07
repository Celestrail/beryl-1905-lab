"""195 @18.1 adopt FINAL pass + i1905 cabling reality check.
User confirmed 195 is now at OOB 18.1. Goal: arm its joiner side, watch Beryl adopt,
AND verify the physical i1905 path (GL i1905d listens eth1/ra0/rax0/rax3, NOT br-lan).
[1] Beryl: gl-mesh up/crash baseline, re-arm registrar + onbd_code, ensure 195 unblocked,
    which iface is e0:1f:2b on + does i1905d RX it on ANY iface
[2] 195 @18.1: login(factory pw); chk/workMode/root_info; demote to AP_Bridge if RGW/ROOT;
    read backhaul/wan status (is it scanning for a backhaul?); start zerotouch
[3] 3-min crash-guarded watch on Beryl: i1905d RX types (esp 0x0007/0x0008/0x0009), gl-mesh
    'adding agent'/'PRECONFIG-authorized', onbd_scan_status nodes, get_topology
[4] verdict incl. the cabling answer"""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"

def q(c, t=60):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [1] Beryl state + i1905 cabling reality ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("re-arm:", q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -1; "
     "ubus call gl-mesh status 2>/dev/null | grep -aA3 onbd_code | head -4").replace("\n"," ")[:120])
print("195 unblock:", q("nft delete table inet gl_195block 2>/dev/null; /etc/init.d/gl195block disable 2>/dev/null; "
     "echo block=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24')"))
print("which iface 195 L2 on Beryl:", q("ip neigh 2>/dev/null | grep -ai 'e0:1f:2b' | head -4")[:300] or "(none on br-lan now)")
print("does i1905d see 195 on ANY iface (eth1/ra0/rax*):", q("grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | grep -aoE 'ifname: [a-z0-9]+' | sort | uniq -c; "
     "echo 'total 195 i1905 lines: ' $(grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null)")[:200])

print("\n== [2] 195 @18.1 ==")
w = Beacon2("192.168.18.1", "admin", PW)
d = w.login()
if not (isinstance(d,dict) and "sid" in d):
    print("18.1 login FAILED:", str(d)[:140]); print("verdict: 195 not reachable at 18.1 - is its OOB mgmt cable still on PC Ethernet4(18.4)?"); sys.exit(0)
chk = w.get("login_app.cgi?chk")
wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ms = w.get("mesh_status_web_app.cgi")
ri = ms.get("root_info"); bd = ms.get("beacon_detail")
print("195: serial=%s onboard=%s gwstatus=%s workMode=%s" % (chk.get("gwsnum"), chk.get("onboard"), chk.get("gwstatus"), wm))
print("    root_info:", json.dumps(ri)[:220])
try:
    wan = w.get("wan_internet_status_web_app.cgi")
    print("    wan/backhaul:", json.dumps(wan)[:240])
except Exception as e:
    print("    wan read:", str(e)[:60])
# demote to beacon-joiner if still root/RGW
if (wm or "").upper() in ("RGW","ROOT","AP") or "ROOT" in json.dumps(ri).upper():
    r = w.s.post(w.base+"/whw_beacon_mode_app_web_app.cgi", data=("csrf_token=%s&act=setWorkMode&brEnable=1"%w.token), timeout=15)
    print("    demote -> %d %s" % (r.status_code, r.text.strip()[:90]))
    time.sleep(8)
    print("    workMode now:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
# zerotouch: read + start
try:
    zt = w.get("whw_zerotouchonb_status_app.cgi"); print("    zerotouch status:", json.dumps(zt)[:220])
except Exception as e:
    print("    zerotouch status err:", str(e)[:60])
armed=False
for body in ["act=start&gmode=start","gmode=start","act=start"]:
    try:
        r2 = w.s.post(w.base+"/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s"%(w.token,body)), timeout=15)
        t=r2.text.strip(); print("    zerotouch %-22s -> %d %s"%(body,r2.status_code,t[:130]))
        if r2.status_code==200 and "403" not in t and '"result":-1' not in t: armed=True; break
    except Exception as e:
        print("    zerotouch %-22s -> %s"%(body,str(e)[:50]))
print("    zerotouch started:", armed)

print("\n== [3] Beryl adopt watch 3min (crash-guarded) ==")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>/dev/null; echo scanned")
adopted=False
for i in range(18):
    time.sleep(10)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | awk '{print $1,$3,$6,$7,$NF}' | sort | uniq -c" % IL)
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|got valid|invalid format|authorized' | tail -4" % GL)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    print("  +%2ds: up=%s crash=%d scan=[%s] topo=%s" % (10*(i+1), up, ba, st[:55], topo))
    if rx: print("      i1905: " + rx.replace("\n"," | ")[:220])
    if gl: print("      gl-mesh: " + gl.replace("\n"," | ")[:220])
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba > ba0 or not up:
        print("  !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -5 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo:
        adopted=True; print("  >>> 195 IN GL TOPOLOGY!"); break

print("\n== [4] verdict ==")
print("adopted=%s | Beryl crash %d->%d" % (adopted, ba0, int(q("grep -ac 'bad argument #2' /var/log/gl-mesh") or "0")))
try:
    ri2 = w.get("mesh_status_web_app.cgi").get("root_info")
    print("195 root_info now:", json.dumps(ri2)[:300])
except Exception as e: print("195 re-read:", str(e)[:60])
print("CABLE NOTE: if 195 i1905 RX stayed 0 on Beryl -> 195 is on a LAN (br-lan) port; GL i1905d only listens eth1/radios,")
print("           so its joiner frames never reach Beryl. Move 195's backhaul cable into Beryl's WIRELESS-5G-backhaul or wired-backhaul (eth1) path.")
print("DONE")


