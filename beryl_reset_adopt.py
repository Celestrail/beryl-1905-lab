"""RESET-ADOPT 195: open 195's out-of-box zero-touch window while Beryl registrar is hot.
[1] re-arm Beryl registrar (fresh): onboarding UCI + enable_wps + trigger_onbd_scan; read onbd_code/wps; gl-mesh UP; crash baseline
[2] 195 @8.195 pre-reset snapshot (serial, workMode, root_info)
[3] fire reset: POST /restore_web_app.cgi?restore_glb + csrf  (200 'done reboot' expected)
[4] 90s re-appearance: i1905d SEARCH(0x0007) from 195 + Beryl 0x0008 reply; sweep 8.x & 18.x for 195 web
[5] 4-min crash-guarded join watch: i1905 0x0007/0x0008/0x0009/0x000c, gl-mesh adopt lines, get_topology e0:1f:2b
[6] verdict + 195 root_info (should list Beryl 94:83:c4 / a2831544 as root)
Guard v2 is live on Beryl (crash should stay 0). Re-block 195 on any crash move."""
import os, sys, time, json, socket, threading
sys.path.insert(0, os.getcwd())
import paramiko
from nokia_beacon2 import Beacon2

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"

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

print("== [1] re-arm Beryl registrar (fresh) ==")
c=connect()
print(run(c, "uci set gl-mesh.@base[0].onboard=1 2>/dev/null; uci set gl-mesh.@base[0].new_join_confirmed=1 2>/dev/null; echo flags-set", 40).strip())
r = run(c, "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -2", 30)
print("enable_wps:", r.strip() or "(accepted)")
print("onbd_scan:", run(c, "ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -2", 30).strip()[:80])
code = run(c, "ubus call gl-mesh status 2>/dev/null | grep -aA3 'onbd_code' | head -4", 40)
print("onbd_code:", code.strip().replace("\n"," ")[:100])
up0 = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
ba0 = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
il0 = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
gl0 = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
print("gl-mesh up=%s crash=%d i1905d_lines=%d gl_lines=%d" % (up0, ba0, il0, gl0))
if not up0:
    print("gl-mesh DOWN -> stabilize before reset"); print(run(c, "/etc/init.d/gl-mesh start 2>&1|head -2", 60).strip())
    time.sleep(12); c.close(); c=connect()
    il0 = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
    gl0 = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    ba0 = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
c.close()

print("\n== [2] 195 pre-reset snapshot ==")
w = Beacon2("192.168.8.195", "admin", PW)
d = w.login()
if isinstance(d, dict) and "sid" in d:
    chk = w.get("login_app.cgi?chk")
    print("serial:", chk.get("gwsnum"), "| onboard:", chk.get("onboard"), "| gwready:", chk.get("gwready"))
    print("workMode:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    print("root_info:", json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:240])
    print("[3] FIRING 195 FACTORY RESET (restore_glb) ...")
    rr = w.s.post(w.base + "/restore_web_app.cgi?restore_glb", data="csrf_token=%s" % w.token,
                  timeout=15, allow_redirects=False)
    print("   reset -> %d %s" % (rr.status_code, rr.text.strip()[:100]))
else:
    print("195 login FAILED:", str(d)[:120], "- cannot reset via web; abort")
    sys.exit(0)

print("\n== [4] 90s: catch 195 out-of-box i1905 burst ==")
seen_search=False; seen_wsc=False
for i in range(9):
    time.sleep(10)
    c=connect()
    rx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+' | tail -5" % il0, 40)
    c.close()
    tag = "  +%2ds:" % (10*(i+1))
    if rx.strip():
        for ln in rx.strip().split("\n"):
            if "0x0007" in ln: seen_search=True
            if "0x0009" in ln or "0x000c" in ln: seen_wsc=True
        print(tag, "i1905:", rx.strip().replace("\n"," | ")[:260])
    else:
        print(tag, "(no 195 i1905 yet)")
    il0 = int(run(connect(), "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or il0) if False else il0
# sweep for 195 web reappearing (best-effort, 8.x + 18.x)
print("sweeping 195 web on 8.x/18.x ...")
def probe(ipport):
    try:
        s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(0.4)
        s.connect(ipport); return True
    except Exception: return False
hits=[]
for sub in ["192.168.8", "192.168.18"]:
    for i in range(1,255):
        if probe((("%s.%d" % (sub,i)), 443)): hits.append("%s.%d"% (sub,i))
print("   195 web candidates:", sorted(set(hits)) or "(none on 443 - L2 join still possible)")

print("\n== [5] 4-min crash-guarded join watch ==")
adopted=False
for i in range(24):
    time.sleep(10)
    c=connect()
    rx  = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % il0, 40)
    gl  = run(c, "awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add|on_pairing' | tail -4" % gl0, 40)
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    line = "  +%2ds: crash=%d up=%s topo195=%s" % (10*(i+1), ba, up, topo)
    if rx.strip(): line += " i1905: " + rx.strip().replace("\n"," | ")[:200]
    print(line)
    if gl.strip(): print("        GL:", gl.strip().replace("\n"," | ")[:220])
    if ba > ba0 or not up:
        print("  !! crash move / down -> RE-BLOCK 195")
        print(run(c, REBLOCK, 40).strip()); c.close()
        print("guard did NOT hold; re-blocked for safety."); sys.exit(0)
    il0 = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or il0)
    gl0 = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or gl0)
    if topo:
        adopted=True; break
    c.close()

print("\n== [6] verdict ==")
if adopted:
    c=connect()
    print("GL TOPOLOGY:", run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 600", 40).strip()[:500])
    c.close()
    print(">>> 195 ADOPTED")
    print("Post-check 195 root_info (retry any candidate):")
else:
    print("no adoption this window. guard held (crash frozen at %d). search_seen=%s wsc_seen=%s" % (ba0, seen_search, seen_wsc))
    print(">>> 195 out-of-box window may have lapsed or 195 not on Beryl's i1905 segment.")
print("DONE")



