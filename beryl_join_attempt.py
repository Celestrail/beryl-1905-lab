"""JOIN ATTEMPT with guard v2 holding:
[1] Beryl: re-assert onboarding UCI flags + arm registrar (enable_wps, trigger_onbd_scan, read onbd_code/wps field)
[2] 195 @8.195: try zerotouch gmode=start + status read (was 403 under OOB-root; retry now in AP_Bridge)
[3] 4-min crash-guarded watch: i1905d SEARCH/WSC frames, gl-mesh adopt lines, get_topology
[4] verdict; if no WSC: user-PBC procedure + fallback reset-burst plan
Reversible: crash-guard re-blocks 195 on any crash move."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
import paramiko
from nokia_beacon2 import Beacon2

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

REBLOCK = ("nft add table inet gl_195block 2>/dev/null; "
 "nft add chain inet gl_195block filter_input '{ type filter hook input  priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "/etc/init.d/gl195block start 2>/dev/null; echo re-blocked")

print("== [1] arm Beryl registrar ==")
c=connect()
print("flags:", run(c, "uci set gl-mesh.@base[0].onboard=1 2>/dev/null; uci set gl-mesh.@base[0].new_join_confirmed=1 2>/dev/null; grep -aE 'onboard|new_join' /etc/config/gl-mesh", 40).strip())
for i in range(3):
    r = run(c, "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3", 30)
    print("enable_wps attempt %d: %s" % (i+1, r.strip()[:100] or "(accepted)"))
    time.sleep(3)
wps = run(c, "ubus call gl-mesh status 2>/dev/null | grep -aA8 '\"wps\"' | head -10", 40)
print("wps field:", wps.strip().replace("\n", " ")[:180])
print("onbd_scan:", run(c, "ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -2", 30).strip()[:80])
code = run(c, "ubus call gl-mesh status 2>/dev/null | grep -aA3 'onbd_code' | head -5", 40)
print("onbd_code:", code.strip().replace("\n", " ")[:120])
ba0 = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
il0 = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
gl0 = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
print("baseline crash=%d i1905d_lines=%d gl_lines=%d" % (ba0, il0, gl0))
c.close()

print("\n== [2] 195 zerotouch/beacon trigger @8.195 ==")
try:
    w = Beacon2("192.168.8.195", "admin", PW)
    d = w.login()
    if isinstance(d, dict) and "sid" in d:
        for body in ["gmode=start", "act=start&gmode=start", "onboard=1"]:
            r = w.s.post(w.base + "/whw_zerotouchonb_app.cgi",
                         data=("csrf_token=%s&%s" % (w.token, body)), timeout=12)
            print("  zerotouch %-24s -> %d %s" % ("?"+body, r.status_code, r.text.strip()[:100]))
            if r.status_code == 200 and "403" not in r.text and "result\":-1" not in r.text:
                print("   >>> zerotouch ACCEPTED:", r.text.strip()[:150]); break
        ms = w.get("mesh_status_web_app.cgi")
        print("195 root_info:", json.dumps(ms.get("root_info"))[:240])
        print("195 workMode:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    else:
        print("195 login fail:", str(d)[:120])
except Exception as e:
    print("195 err:", str(e)[:90])

print("\n== [3] 4-min crash-guarded join watch ==")
adopted=False
for i in range(24):
    time.sleep(10)
    c=connect()
    rx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ dst: [0-9a-f:]+ type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c | tail -6" % il0, 40)
    wsc = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009\\|0x000c'" % il0, 40)
    gl = run(c, "awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add' | tail -4" % gl0, 40)
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    wsc_n = int(wsc or "0")
    line = "  +%2ds: crash=%d wsc195=%s topo195=%s %s" % (10*(i+1), ba, wsc_n, topo, ("GL: "+gl.strip().replace("\n"," | "))[:160] if gl.strip() else "")
    print(line)
    if rx: print("    i1905: " + rx.strip().replace("\n", " | ")[:240])
    if ba > ba0 or up is False:
        print("  !! crash move / down -> RE-BLOCK")
        print(run(c, REBLOCK, 40).strip()); c.close()
        sys.exit("guard did not hold under live join traffic")
    il0 = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or il0)
    gl0 = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or gl0)
    if topo:
        adopted=True
        break
    c.close()

print("\n== [4] verdict ==")
if adopted:
    c=connect()
    print("TOPOLOGY:", run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 600", 40).strip()[:500])
    c.close()
    print(">>> 195 IS A GL MESH NODE")
else:
    print("no adoption yet. Guard held (crash frozen at %d)." % ba0)
    print("NEXT OPTIONS:")
    print("  (a) USER: press 195's PBC button now (registrar armed, onbd_code rotating) -> rerun this watch")
    print("  (b) fresh-reset 195 so its i1905 burst lands while registrar is hot (crash-guarded)")
    print("  (c) flash workstream: child agent is writing beryl_flash_workstream.md")
print("DONE-JOIN")



