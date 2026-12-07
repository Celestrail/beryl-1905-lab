"""Post-reboot check: is 193 back to AP_Bridge on Beryl's LAN (.193)? Does it now
emit 1905? What root does it hold? Beryl side + UI side in one pass."""
import os, sys, json
sys.path.insert(0, os.getcwd())
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
from beryl_ssh import BerylSSH
ssh = BerylSSH()
def run1(cmd, t=20):
    r = ssh.run(cmd, timeout=t)
    s = r[0] if isinstance(r, tuple) else r
    return s.strip() if isinstance(s, str) else ""

print("=== Beryl ===")
print("leases:", run1("cat /tmp/dhcp.leases 2>/dev/null | grep '8f:a9'", 15) or "(none)")
print("i1905d 193 frames:", run1("grep -ac '8f:a9' /var/log/i1905d.log") )
print(run1("grep -a '8f:a9' /var/log/i1905d.log | tail -n 6")[:600])

import gl_router as G
sid = G.login("root", "__GLPW__")
wps = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
wps = (wps or {}).get("result", wps) if isinstance(wps, dict) else {}
print("wpslist:", wps.get("wpslist"))

print("\n=== 193 UI ===")
from nokia_beacon2 import Beacon2
up = False
for host in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(host, "admin", P)
        if n.login():
            wm = n.get("whw_beacon_mode_app.cgi?getWorkMode")
            st = n.get("mesh_status_web_app.cgi")
            print("%s : workMode=%s root=%s beacons=%s" % (
                host, wm.get("workMode"), json.dumps(st.get("root_info")),
                json.dumps(st.get("beacon_detail"))[:300]))
            up = True
            break
        else:
            print(host, ": login failed")
    except Exception as ex:
        print("%s : unreachable (%s)" % (host, str(ex)[:45]))
if not up:
    print("193 UI still down (rebooting) - Beryl lease/i1905d above is the live view")
print("DONE")

