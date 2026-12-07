"""CRASH-GUARDED join watch now that 195 is AP_Bridge @ 8.195 (user-cabled to br-lan).
[1] arm Beryl registrar: enable_wps pbc@all (retry) + trigger_onbd_scan
[2] baseline: gl-mesh up, crash count, i1905d line mark, topology
[3] 90s watch: i1905d RX/TX involving e0:1f:2b, gl-mesh 'add nodes'/'PRECONFIG'/'adding agent',
    get_topology for e0:1f:2b; crash-guard re-blocks on any crash move
[4] 195-side: try to trigger a fresh mesh scan/beacon (mesh scan CGI) if available
Reversible; guard already in place."""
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

print("== [1] arm registrar ==")
c=connect()
wps = run(c, "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3", 40)
print("enable_wps:", wps.strip()[:120] or "(ok)")
print("onbd_scan:", run(c, "ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -2", 40).strip()[:120])
print("registrar wps field:", run(c, "ubus call gl-mesh status 2>/dev/null | grep -aA6 '\"wps\"' | head -8", 40).strip()[:200])
out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
            "ILINES=$(wc -l < /var/log/i1905d.log 2>/dev/null) GLINES=$(wc -l < /var/log/gl-mesh 2>/dev/null)", 40)
print("[2] baseline:", out.strip())
up0 = "UP=1" in out
ba0 = int(out.split("CRASH=")[1].split()[0])
il = int(out.split("ILINES=")[1].split()[0]); gl = int(out.split("GLINES=")[1].split()[0])
c.close()

# [4] trigger a fresh beacon scan on 195 (harmless) to make it emit an i1905 search now
print("\n== [4] trigger 195 fresh scan ==")
try:
    w = Beacon2("192.168.8.195", "admin", PW)
    d = w.login()
    if isinstance(d, dict) and "sid" in d:
        for ep in ["whw_zerotouchonb_app.cgi", "mesh_scan_web_app.cgi"]:
            try:
                r = w.s.post(w.base + "/" + ep, data="csrf_token=%s" % w.token, timeout=12)
                print("  %-28s -> %d %s" % (ep, r.status_code, r.text.strip()[:100]))
            except Exception as e:
                print("  %-28s -> %s" % (ep, str(e)[:60]))
    else:
        print("195 login fail:", str(d)[:100])
except Exception as e:
    print("195 trigger err:", str(e)[:80])

print("\n== [3] 90s crash-guarded join watch ==")
adopted = False
for i in range(9):
    time.sleep(10)
    c=connect()
    rx  = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | tail -3" % il, 40)
    glx = run(c, "awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|e0:1f:2b' | tail -4" % gl, 40)
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    guard = run(c, "tail -2 /tmp/ffi_guard.log 2>/dev/null | tr '\n' ' '", 40)
    print("   +%2ds: crash=%d topo195=%s guardlog=[%s]" % (10*(i+1), ba, topo, guard.strip()[:80]))
    if rx:  print("      i1905 195:", rx.strip().replace("\n"," | ")[:220])
    if glx: print("      gl-mesh  :", glx.strip().replace("\n"," | ")[:220])
    if ba > ba0:
        print("   !! CRASH MOVED -> RE-BLOCKING")
        print(run(c, REBLOCK, 40).strip()); c.close()
        print("guard did NOT hold. Stopping to inspect crash tail."); c.close()
        sys.exit(0)
    if topo and not adopted:
        adopted = True
        print("   >>> GL TOPOLOGY NOW CONTAINS 195")
    c.close()

print("\n== final ==")
c=connect()
print("gl-mesh up:", "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40))
print("topology:", run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 500", 40).strip()[:400] or "(empty)")
print("adopted:", adopted)
c.close()
print("DONE-WATCH")



