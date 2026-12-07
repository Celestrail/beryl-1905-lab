"""195 OOB @18.1 joiner arm + Beryl registrar re-arm + crash-guarded adopt watch.
Beryl NOT rebooted (stable, overlays live). 195 is out-of-box on its OOB subnet per user.
[1] Beryl: gl-mesh up/crash, i1905d up, re-arm registrar (enable_wps + trigger_onbd_scan), onbd_code
[2] 195 @18.1: factory pw login; chk/workMode/root_info; demote to AP_Bridge if root/RGW;
    start zerotouch (OOB window); read status back
[3] 4-min crash-guarded watch: 195 i1905 RX types, WSC 0x0009/0x000c, onbd_scan_status nodes,
    get_topology, gl-mesh adopt lines; re-block 195 on crash move
[4] 195 self-view root_info (should now list Beryl MAC_09 / a2831544f5fdb6ed)
Reversible: overlays persist; re-block command staged."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"

def q(c, t=60):
    b = BerylSSH()
    rc, o, e = b.run(c, timeout=t)
    b.close()
    return (o or "").strip()

print("== [1] Beryl re-arm ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "I1905=$(ubus list 2>/dev/null|grep -ac i1905d) PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("enable_wps:", q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -2")[:100] or "(accepted)")
print("trigger_onbd_scan:", q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -2")[:100])
print("onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA3 onbd_code | head -4").replace("\n", " ")[:80])
# make sure 195 is NOT L2-blocked so its i1905 frames reach Beryl (block was removed earlier)
print("195 block:", q("nft list ruleset 2>/dev/null | grep -ac 'MAC_24'") , "-> if >0 removing")
print(q("nft delete table inet gl_195block 2>/dev/null; /etc/init.d/gl195block disable 2>/dev/null; echo unblocked"))

print("\n== [2] 195 @18.1 joiner arm ==")
w = Beacon2("192.168.18.1", "admin", PW)
d = w.login()
if not (isinstance(d, dict) and "sid" in d):
    print("18.1 login FAILED:", str(d)[:150]); sys.exit(0)
chk = w.get("login_app.cgi?chk")
print("chk: serial=%s onboard=%s gwstatus=%s gwready=%s" % (chk.get("gwsnum"), chk.get("onboard"), chk.get("gwstatus"), chk.get("gwready")))
wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ri = w.get("mesh_status_web_app.cgi").get("root_info")
print("workMode=%s root_info=%s" % (wm, json.dumps(ri)[:220]))
# demote to beacon bridge mode (AP_Bridge) if it's in root/RGW
if (wm or "").upper() in ("RGW", "ROOT", "AP") or "ROOT" in json.dumps(ri).upper():
    r = w.s.post(w.base + "/whw_beacon_mode_app_web_app.cgi",
                 data=("csrf_token=%s&act=setWorkMode&brEnable=1" % w.token), timeout=15)
    print("demote -> %d %s" % (r.status_code, r.text.strip()[:100]))
    time.sleep(6)
    print("workMode now:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
zt = w.get("whw_zerotouchonb_status_app.cgi")
print("zerotouch status:", json.dumps(zt)[:240])
armed = False
for body in ["act=start&gmode=start", "gmode=start", "act=start"]:
    r2 = w.s.post(w.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s" % (w.token, body)), timeout=15)
    t = r2.text.strip()
    print("zerotouch %-22s -> %d %s" % (body, r2.status_code, t[:140]))
    if r2.status_code == 200 and "403" not in t and '"result":-1' not in t:
        armed = True; break
print("zerotouch armed:", armed)

print("\n== [3] 4-min crash-guarded adopt watch ==")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
adopted = False
for i in range(24):
    time.sleep(10)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+' | sed 's/ mid.*//' | awk '{print $1, $3, $6, $7}' | sort | uniq -c | tail -8" % IL)
    wsc = int(q("awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009\\|0x000c'" % IL) or "0")
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add|got valid|invalid format|authorized' | tail -4" % GL)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 250").replace("\n", " ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    print("  +%2ds: up=%s crash=%d wsc_new=%d scan=[%s] topo=%s" % (10*(i+1), up, ba, wsc, st[:70], topo))
    if rx: print("      i1905: " + rx.replace("\n", " | ")[:240])
    if gl: print("      gl-mesh: " + gl.replace("\n", " | ")[:240])
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL)
    GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba > ba0 or not up:
        print("  !! crash move / down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo re-blocked")
        print(q("tail -6 /var/log/gl-mesh"))
        sys.exit("guard did not hold; 195 re-blocked")
    if topo:
        adopted = True
        print("  >>> 195 IN GL TOPOLOGY!")
        break

print("\n== [4] 195 self-view ==")
try:
    ms = w.get("mesh_status_web_app.cgi")
    ri2 = ms.get("root_info")
    bd = ms.get("beacon_detail")
    print("root_info:", json.dumps(ri2)[:300])
    print("lists Beryl (%s): %s" % (BERYL_SRN, BERYL_SRN in json.dumps(ri2) or BERYL_SRN in json.dumps(bd)))
    print("beacon_detail:", json.dumps(bd)[:300])
    zt2 = w.get("whw_zerotouchonb_status_app.cgi")
    print("zerotouch now:", json.dumps(zt2)[:240])
except Exception as e:
    print("195 re-read:", str(e)[:80])

print("\n== verdict ==")
print("adopted=%s | Beryl crash baseline %d -> %d" % (adopted, ba0, int(q("grep -ac 'bad argument #2' /var/log/gl-mesh") or "0")))
if not adopted:
    print("if 195 emitted SEARCH but WSC didn't complete -> registrar finalization; next: fire add_nodes under the open gate + check 'got valid/invalid format' lines")
    print("if 195 emitted nothing -> its i1905 fronthaul cable must reach Beryl br-lan (OOB 18.x alone can't carry i1905)")
print("DONE-ARM195")


