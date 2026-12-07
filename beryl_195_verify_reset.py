"""RECOVERY / VERIFY (read-only, NO mutations): after the 195 factory-reset POST
that dropped the socket (reboot signature), check:
[1] is 195 reachable + in onboarding mode now? (onboard / workMode / gwready)
[2] Beryl ungated open controller: Agents connected (was 1), any e0:1f:2b adopt
[3] Beryl i1905d RX of e0:1f:2b (195's own agent SEARCHing?) + gl-mesh log
Pure reads; if 195 is mid-reboot it'll just be unreachable - that's fine."""
import os, sys, json, time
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

print("== [1] 195 state (poll for ~120s; it may still be rebooting) ==")
up = False
for i in range(12):
    time.sleep(10)
    try:
        c = Beacon2(H195, "admin", PW)
        if c.login():
            j = c.get("login_app.cgi?chk") or {}
            wm = c.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}
            print("  [%2ds] 195 UP: onboard=%s workMode=%s gwready=%s gwsnum=%s"
                  % (10*(i+1), j.get("onboard"), wm.get("workMode"),
                     j.get("gwready"), j.get("gwsnum")))
            up = True
            # mesh_status tells whether it now sees Beryl / is a beacon of someone
            try:
                ms = c.get("mesh_status_web_app.cgi")
                print("        mesh_status:", json.dumps(ms)[:300])
            except Exception:
                pass
            break
        else:
            print("  [%2ds] 195 not reachable (rebooting / not up yet)" % (10*(i+1)))
    except Exception as e:
        print("  [%2ds] 195 unreachable (%s)" % (10*(i+1), str(e)[:40]))
print("195 up:", up)

# Beryl side
_b = BerylSSH()
print("\n== [2] Beryl ungated open controller ==")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)[:600])
print("\n== [3] Beryl i1905d RX of 195's own agent + gl-mesh adoption ==")
print("-- i1905d RX lines for e0:1f:2b (whole log) --")
print(bsh("grep -a 'RX src: %s' /var/log/i1905d.log 2>/dev/null | tail -8" % CTR_MAC))
print("-- gl-mesh: 195 adopt / add-node lines (last 15) --")
print(bsh("grep -aiE 'e0:1f:2b|adding agent|add nodes|AgentConnected|onboard|PRECONFIG' /var/log/gl-mesh /tmp/log/gl-mesh.00* 2>/dev/null | tail -15"))
print("-- i1905d eth1 neighbours (did 195's own agent show up?) --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aA3 'eth1' | head -12"))

# Also check if Beryl's open controller learned a NEW agent via AMX
print("-- open controller agent-connected (AMX) --")
print(bsh("ubus call 'X_PRPLWARE-COM_Controller' status 2>&1 | head -20 || echo '(method n/a)'"))

_b.close()
print("\nDONE")


