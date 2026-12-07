"""195 final: ordered unblock + fresh OOB rejoin against the now-stable, WPS-armed gl-mesh.
Pre-state (proven last pass): gl-mesh stable + WPS 'active' rax0; 195 L2-blocked on Beryl (nft inet gl_195block).
[1] correct gl-mesh liveness (ubus ground-truth + 30s stability + WPS still active)
[2] re-reset 195 at 18.1 (while blocked) -> fresh OOB onboarding window
[3] wait ~45s for fresh boot, then UNBLOCK 195 on Beryl (nft delete table inet gl_195block)
[4] watch 4 min: i1905d WSC 0x0009/0x000c from 195, gl-mesh 'add nodes success'/on_pairing,
    GL topology (195 node), AND gl-mesh PID stability.
GATE: if gl-mesh restarts/crash-loops on unblock -> STOP, firmware decision.
"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    last = "(err)"
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t)
            last = (out or "").strip()
            break
        except Exception:
            last = "(ssh drop, retry)"
            time.sleep(3)
    return last

def gl_pid():
    return bsh("ps -A 2>/dev/null | grep -a 'gl-mesh' | grep -aviE 'grep|gl-mesh-old|gl-mesh-switch' | awk '{print $1}' | head -1")

def gl_up():
    return bsh("ubus call gl-mesh status '{}' 2>&1 | head -c 40")

def restart_count():
    return bsh("grep -ac 'gl-mesh version: 1.0.1' /var/log/gl-mesh 2>/dev/null")

print("== [1] gl-mesh liveness + stability (ubus ground-truth + restart counter; ps broken on this box) ==")
u1 = gl_up()
print("ubus gl-mesh status responds:", u1[:60].replace("\n", " "))
r0 = restart_count()
time.sleep(30)
r1 = restart_count()
print("restart-counter %s -> %s over 30s: %s" % (r0, r1, "STABLE" if r0 == r1 else "RESTARTING!"))
wps = bsh("ubus call gl-mesh status 2>/dev/null | grep -aA3 '\"wps\"' | grep -a '\"status\"' | head -1")
print("wps status:", wps)
if not u1.startswith("{") or r0 != r1:
    print("!! gl-mesh not stable - abort before unblock"); b.close(); sys.exit(0)

print("\n== [2] re-reset 195 @ 18.1 (still L2-blocked on Beryl) ==")
try:
    import requests, urllib3
    urllib3.disable_warnings()
    from nokia_beacon2 import Beacon2
    w = Beacon2("192.168.18.1", "admin", os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__"))
    if w.login():
        r = w.s.post(w.base + "/restore_web_app.cgi?restore_glb", data="csrf_token=%s" % w.token,
                     timeout=12, allow_redirects=False)
        print("195 reset -> %d %s" % (r.status_code, r.text.strip()[:90]))
    else:
        print("18.1 login FAIL - cannot re-reset; proceeding to unblock anyway (fresh OOB already)")
except Exception as e:
    print("18.1 reset ERR", str(e)[:80])

print("\n== [3] wait ~50s for fresh 195 OOB boot, then UNBLOCK on Beryl ==")
time.sleep(50)
print("unblock:", bsh("nft delete table inet gl_195block 2>/dev/null; echo removed; "
                       "nft list tables 2>/dev/null | grep -ac gl_195block"))
# confirm 195 frames flow again
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
time.sleep(15)
new195 = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'" % mk_i)
print("195 frames flowing again (RX count since unblock):", new195)

print("\n== [4] watch join completion (~4 min) ==")
mk_i2 = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g2 = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
r_watch = restart_count()
crash = False
for i in range(24):
    time.sleep(10)
    wsc = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c|0x0008' | tail -3" % mk_i2, t=14)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG-CANDIDATE|SUCCESS' | tail -3" % mk_g2, t=14)
    rn = restart_count()
    line = "[%2ds] glmesh-restarts=%s" % (10 * (i + 1), "OK" if rn == r_watch else "CRASH! +%s" % (int(rn or 0) - int(r_watch)))
    if rn != r_watch:
        crash = True
    if wsc: line += " | WSC: " + wsc.replace("\n", " ")[:200]
    if gl: line += " | GL: " + gl.replace("\n", " ")[:160]
    print(line)
    mk_i2 = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i2)
    mk_g2 = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g2)
    r_watch = int(rn or r_watch)
    if "add nodes success" in gl:
        break
print("\n== [5] GL topology + crash verdict ==")
topo = bsh("ubus call gl-mesh get_topology 2>/dev/null | head -c 900")
print("gl-mesh get_topology:\n" + (topo or "(empty)"))
topo_nodes = topo or ""
if "e0:1f:2b" in topo_nodes:
    print("195 PRESENT in GL topology -> web view should show Node_b3:81 ONLINE")
print(bsh("grep -ac 'gl-mesh version: 1.0.1' /var/log/gl-mesh") , "total; new since watch:",
      bsh("awk '/gl-mesh version/{c++} END{print c}' /var/log/gl-mesh 2>/dev/null | tail -1"))
if crash:
    print("\n>>> gl-mesh PID CHANGED -> crash loop RE-TRIGGERED on unblock. This is the vendor broker.lua wall.")
    print(">>> RE-BLOCKING 195 to protect Beryl, then STOP for firmware decision.")
    print(bsh("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
              "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
              "nft list ruleset inet gl_195block 2>/dev/null | head -10; echo re-blocked"))
else:
    print("\n>>> gl-mesh STABLE through unblock. 195 join state: see topology above.")
b.close()
print("\nDONE")


