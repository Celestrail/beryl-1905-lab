"""A' DECISIVE: factory-reset 195 -> it boots into onboarding/search mode ->
Beryl's ungated open controller adopts it. No PC spoofing, no Beryl reflash.
[1] login 195 + fire POST /restore_web_app.cgi (csrf + act=do_factory_default)
[2] wait for 195 to reboot + come back in onboarding mode
[3] watch Beryl: prplmesh agent count, i1905d RX of e0:1f:2b, gl-mesh log
[4] final: confirm 195 is now a beacon of Beryl (mesh_status / i1905d neighbour)
"""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

H195 = "192.168.8.195"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
CTR_MAC = "MAC_24"

def bsh(cmd, t=30):
    global _b
    try:
        rc, out, err = _b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

# === [1] factory reset 195 ===
print("== [1] 195 login + factory reset ==")
w = Beacon2(H195, "admin", PW)
if not w.login():
    print("195 login FAIL"); sys.exit(0)
print("195 login OK, token=%s" % str(w.token)[:12])

# Confirm the standard factory-reset call (bundle verb do_factory_default)
# is accepted BEFORE committing to the reboot+watch. A clean 200 with a
# reset/ack body = it took. Anything else = wrong call, stop without reboot.
print("-- confirm reset CGI (read-only GET first) --")
try:
    g = w.s.get(w.base + "/restore_web_app.cgi", timeout=10)
    print("GET /restore_web_app.cgi -> %d %s" % (g.status_code, g.text.strip()[:120]))
except Exception as e:
    print("GET restore_web_app.cgi ERR", str(e)[:60])

print("-- fire standard factory reset (act=do_factory_default) --")
r = w.s.post(w.base + "/restore_web_app.cgi",
             data="act=do_factory_default&csrf_token=%s" % w.token, timeout=15)
body = r.text.strip()[:200]
print("reset POST -> %d %s" % (r.status_code, body))
took = r.status_code == 200 and any(k in body.lower() for k in
                                   ("result", "reset", "reboot", "ok", "success", "done"))
if not took:
    print("!! standard reset not accepted; trying deep_factory variant")
    r2 = w.s.post(w.base + "/restore_web_app.cgi?deep_factory",
                  data="act=do_deep_factory_reset&csrf_token=%s" % w.token, timeout=15)
    print("deep POST -> %d %s" % (r2.status_code, r2.text.strip()[:160]))
    took = r2.status_code == 200
if not took:
    print("=> reset call rejected (403/404/bad-param). 195 NOT touched. Stop; fix CGI.")
    _b = BerylSSH(); _b.close()
    sys.exit(0)
print("195 now rebooting into onboarding...")

# === [2] wait for 195 to come back in onboarding mode ===
print("\n== [2] poll 195 back (onboard:1 / fresh identity) ==")
got_onboard = False
for i in range(24):  # ~4 min
    time.sleep(10)
    try:
        chk = Beacon2(H195, "admin", PW)
        if chk.login():
            j = chk.get("login_app.cgi?chk")
            ob = j.get("onboard")
            gw = j.get("gwsnum")
            print("  [%2ds] 195 up: onboard=%s gwsnum=%s gwready=%s" % (10*(i+1), ob, gw, j.get("gwready")))
            if ob in (1, "1", True):
                got_onboard = True
                print("  >>> 195 IS IN ONBOARDING MODE - agent should be SEARCHing now")
                break
            # still up but not onboard: maybe it came back as AP_Bridge root again
            # check workmode
            wm = chk.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
            print("    workMode=%s" % wm.get("workMode"))
        else:
            print("  [%2ds] 195 not yet reachable (rebooting)" % (10*(i+1)))
    except Exception as e:
        print("  [%2ds] 195 unreachable (%s)" % (10*(i+1), str(e)[:40]))
if not got_onboard:
    print("195 did not come back in onboarding mode within 4 min - check manually")

# === [3] watch Beryl ===
print("\n== [3] Beryl watch (120s) ==")
_b = BerylSSH()
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
for i in range(15):
    time.sleep(8)
    st = bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)
    try:
        ag = json.loads(st).get("Controller", {}).get("Agents connected")
    except Exception:
        ag = "?"
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | tail -2" % (mk_i, CTR_MAC), t=12)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'e0:1f:2b|adding agent|add nodes|AgentConnected|onboard|join' | tail -3" % mk_g, t=12)
    line = "[%2ds] open-agents=%s" % (8*(i+1), ag)
    if rx: line += " | RX(195): " + rx.replace("\n"," ")[:120]
    if gl: line += " | gl-mesh: " + gl.replace("\n"," ")[:140]
    print(line)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    if ag not in ("1", 1, "?"):
        print("\n>>> OPEN CONTROLLER: Agents connected = %s (was 1) -> 195 ADOPTED UNGATED" % ag)
        break

# === [4] final confirmation ===
print("\n== [4] final state ==")
print("-- Beryl prplmesh status --")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)[:600])
print("-- Beryl i1905d: 195 RX count --")
print(bsh("grep -ac 'RX src: %s' /var/log/i1905d.log 2>/dev/null" % CTR_MAC))
print("-- Beryl i1905d neighbours (ubus) --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aA4 'eth1\\|neigh' | head -20"))
# 195 mesh_status (if back)
try:
    w2 = Beacon2(H195, "admin", PW)
    if w2.login():
        ms = w2.get("mesh_status_web_app.cgi")
        print("-- 195 mesh_status --")
        print(json.dumps(ms, indent=1)[:600])
        wm = w2.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
        print("195 workMode now:", wm.get("workMode"))
except Exception as e:
    print("195 mesh_status: %s" % str(e)[:60])
_b.close()
print("\nDONE")


