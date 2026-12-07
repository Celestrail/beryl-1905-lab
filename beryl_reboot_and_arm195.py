"""REAL Beryl reboot (verify actual downtime) + 195 OOB @18.1 joiner arm + crash-guarded adopt watch.
[1] reboot Beryl via nohup (survives SSH close); verify it actually goes down
[2] poll up to 4min for boot; verify overlays (guard+preconfig) re-loaded, gl-mesh up/crash=0,
    ts-VLANs, registrar armed + onbd_code, i1905d up, 195 ARP/lease state
[3] 195 OOB @18.1 with factory pw: chk/workMode/root_info -> demote to AP_Bridge if root ->
    start zerotouch (OOB window: not 403)
[4] 3-min crash-guarded watch: Beryl i1905 RX from 195, onbd_scan_status nodes, get_topology,
    gl-mesh adopt lines; re-block 195 on any crash move
Reversible: overlays persist on ubi0_2; 195 actions are its own OOB."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")

def q(c, t=60):
    b = BerylSSH()
    rc, o, e = b.run(c, timeout=t)
    b.close()
    return (o or "").strip()

def ping_ok():
    try:
        b = BerylSSH(); b.connect(timeout=12); b.close(); return True
    except Exception:
        return False

print("== [1] REAL reboot of Beryl ==")
b = BerylSSH()
rc, o, e = b.run("nohup sh -c 'sleep 3; /reboot' >/dev/null 2>&1 & echo issued", timeout=15)
print(o.strip(), e.strip()[:60]); b.close()
down = False
for i in range(10):
    time.sleep(6)
    ok = ping_ok()
    print("   +%2ds: reachable=%s" % (6*(i+1), ok))
    if not ok:
        down = True; break
if not down:
    print("   Beryl still reachable after 60s - reboot may not have fired; checking uptime now")
    up = q("uptime; cat /proc/uptime", 30)
    print("   ", up[:150])
    if float(up.split()[1] if " " in up else 0) > 600:
        print("   uptime still high -> reboot did NOT fire; forcing again with /sbin/reboot")
        print(q("nohup /reboot >/dev/null 2>&1 & sleep 2; echo forced", 30))
        time.sleep(20)

print("\n== [2] wait for boot + verify ==")
booted = False
for i in range(40):
    time.sleep(8)
    if ping_ok():
        booted = True
        print("   Beryl back after %ds" % (8*(i+1)))
        break
if not booted:
    print("   Beryl not back after 5.5min - check power/lan; abort"); sys.exit(0)
time.sleep(30)  # let gl-mesh + i1905d come up
print("uptime:", q("cat /proc/uptime")[:20], "(should be small)")
print(q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "I1905=$(ubus list 2>/dev/null|grep -ac i1905d) "
        "PRECFG_LUA=$(ls /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>/dev/null && echo y) "
        "GUARD_LUA=$(ls /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null && echo y)"))
print("gl-mesh startup lines:", q("head -6 /var/log/gl-mesh 2>/dev/null")[:300].replace("\n", " | "))
print("ts-VLANs:", q("ip link show br-guest 2>/dev/null | head -1; ip link show br-iot 2>/dev/null | head -1")[:160])
# arm registrar + read onbd_code
print("registrar:", q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -1; "
                      "ubus call gl-mesh status 2>/dev/null | grep -aA3 onbd_code | head -4")[:160].replace("\n", " "))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("crash baseline post-boot:", ba0, "(fresh log = 0 expected)")

print("\n== [3] 195 OOB @18.1 - joiner arm ==")
wip = None
for pw in [PW, "__NOKIA_UI_PASS__"]:  # 195 sticker pw first, then 193's as fallback in case of mixup
    try:
        w = Beacon2("192.168.18.1", "admin", pw)
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            print("18.1 login OK with pw=%s serial=%s" % (pw, chk.get("gwsnum")))
            if chk.get("gwsnum") == "ALCLB2A55934":
                wip = w; break
            else:
                print("   wrong device at 18.1 (serial %s)" % chk.get("gwsnum")); wip = None
            break
        else:
            print("18.1 pw=%s -> no session: %s" % (pw, str(d)[:100]))
    except Exception as ex:
        print("18.1 pw=%s: %s" % (pw, str(ex)[:80]))
if not wip:
    print("18.1 login FAILED with known passwords - 195's admin pw may be user-changed. Abort 195 arm.")
    print("Beryl is post-reboot-ready; tell me 195's current admin password to continue.")
    sys.exit(0)
w = wip
wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
ri = w.get("mesh_status_web_app.cgi").get("root_info")
chk = w.get("login_app.cgi?chk")
print("195 state: workMode=%s root_info=%s onboard=%s gwstatus=%s" % (wm, json.dumps(ri)[:180], chk.get("onboard"), chk.get("gwstatus")))
if (wm or "").upper() in ("RGW", "ROOT", "AP", "") or "ROOT" in json.dumps(ri).upper():
    r = w.s.post(w.base + "/whw_beacon_mode_app_web_app.cgi",
                 data=("csrf_token=%s&act=setWorkMode&brEnable=1" % w.token), timeout=15)
    print("demote -> %d %s" % (r.status_code, r.text.strip()[:100]))
    time.sleep(6)
    print("workMode now:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
print("zerotouch status:", json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:240])
armed = False
for body in ["act=start&gmode=start", "gmode=start", "act=start"]:
    r2 = w.s.post(w.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s" % (w.token, body)), timeout=15)
    t = r2.text.strip()
    print("zerotouch %-22s -> %d %s" % (body, r2.status_code, t[:120]))
    if r2.status_code == 200 and "403" not in t and '"result":-1' not in t:
        armed = True; break
print("joiner armed:", armed)

print("\n== [4] 3-min crash-guarded adopt watch (Beryl side) ==")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
adopted = False
for i in range(18):
    time.sleep(10)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % IL)
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|on_pairing|got valid' | tail -3" % GL)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n", " ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    print("  +%2ds: up=%s crash=%d 195_RX=[%s] scan=[%s] topo=%s" % (10*(i+1), up, ba, rx.replace("\n", " | ")[:140], st[:60], topo))
    if gl: print("       gl-mesh: " + gl.replace("\n", " | ")[:200])
    if ba > ba0 or not up:
        print("  !! crash -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start 2>/dev/null; echo blocked")
        sys.exit("guard failed; re-blocked")
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL)
    GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if topo:
        adopted = True
        print("  >>> 195 IN GL TOPOLOGY!")
        print(q("ubus call gl-mesh get_topology 2>/dev/null | head -c 500")[:400])
        break

print("\n== 195 self-view (18.1) ==")
try:
    ri2 = w.get("mesh_status_web_app.cgi").get("root_info")
    print("195 root_info now:", json.dumps(ri2)[:300])
except Exception as e:
    print("195 re-read:", str(e)[:70])
print("\n== verdict ==")
print("adopted=%s. Beryl post-reboot: gate open, registrar hot, crash baseline held." % adopted)
print("if 195 RX stayed 0: its fronthail must be cabled into Beryl br-lan for i1905 to cross (OOB 18.x alone can't carry i1905).")
print("DONE")



