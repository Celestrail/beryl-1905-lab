"""CONTINUE after 195 demote-reboot: wait for 18.1 OOB web back in AP_Bridge, fire zerotouch,
then crash-guarded adopt watch on Beryl (i1905 RX, WSC, onbd nodes, get_topology).
[1] poll 18.1 up to 90s (post-reboot OOB web); login; confirm workMode AP_Bridge + onboard state
[2] zerotouch: status -> start (gmode=start / act=start) - OOB window => should NOT be 403 now
[3] Beryl 4-min crash-guarded watch; re-block on crash move
[4] 195 self-view: root_info (should list Beryl MAC_09 / a2831544f5fdb6ed) + zerotouch status
Reversible."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"

def q(c, t=60):
    b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close()
    return (o or "").strip()

print("== [1] wait for 195 OOB web back (post demote-reboot) ==")
w = None
deadline = time.time() + 95
while time.time() < deadline:
    try:
        cand = Beacon2("192.168.18.1", "admin", PW)
        d = cand.login()
        if isinstance(d, dict) and "sid" in d:
            chk = cand.get("login_app.cgi?chk")
            if chk.get("gwsnum") == "ALCLB2A55934":
                w = cand; break
            print("   18.1 is %s (not 195)" % chk.get("gwsnum")); break
    except Exception as e:
        print("   18.1: %s" % str(e)[:70])
    time.sleep(6)
if not w:
    print("195 OOB web not back within 90s - is 195's OOB port cabled to our PC (Ethernet4=18.4)?"); sys.exit(0)

chk = w.get("login_app.cgi?chk")
wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ri = w.get("mesh_status_web_app.cgi").get("root_info")
print("195 back: serial=%s onboard=%s workMode=%s root_info=%s" % (
    chk.get("gwsnum"), chk.get("onboard"), wm, json.dumps(ri)[:180]))

print("\n== [2] zerotouch: status + start ==")
try:
    zt = w.get("whw_zerotouchonb_status_app.cgi")
    print("status:", json.dumps(zt)[:300])
except Exception as e:
    print("status read err:", str(e)[:80])
armed = False
for body in ["act=start&gmode=start", "gmode=start", "act=start", "start=1"]:
    try:
        r2 = w.s.post(w.base + "/whw_zerotouchonb_app.cgi",
                      data=("csrf_token=%s&%s" % (w.token, body)), timeout=15)
        t = r2.text.strip()
        print("start %-22s -> %d %s" % (body, r2.status_code, t[:140]))
        if r2.status_code == 200 and "403" not in t and '"result":-1' not in t:
            armed = True; break
    except Exception as e:
        print("start %-22s -> %s" % (body, str(e)[:60]))
print("zerotouch START accepted:", armed)

print("\n== [3] Beryl crash-guarded adopt watch ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
# re-arm scan now (registrar still hot but refresh onbd)
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>/dev/null; echo scanned")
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
        print("  !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo re-blocked")
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo:
        adopted = True
        print("  >>> 195 IN GL TOPOLOGY!")
        break

print("\n== [4] 195 self-view ==")
try:
    ms = w.get("mesh_status_web_app.cgi")
    ri2 = ms.get("root_info"); bd = ms.get("beacon_detail")
    print("root_info:", json.dumps(ri2)[:300])
    print("lists Beryl (%s): %s" % (BERYL_SRN, (BERYL_SRN in json.dumps(ri2)) or (BERYL_SRN in json.dumps(bd))))
    print("beacon_detail:", json.dumps(bd)[:240])
    print("workMode:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as e:
    print("195 re-read:", str(e)[:80])

print("\n== verdict ==")
print("adopted=%s | Beryl crash: %d -> %d" % (adopted, ba0, int(q("grep -ac 'bad argument #2' /var/log/gl-mesh") or "0")))
print("if 195 i1905 RX stayed 0: fronthaul cabling - 195's fronthail port must be cabled into Beryl br-lan; OOB 18.x alone can't carry i1905.")
print("DONE")


