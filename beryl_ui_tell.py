"""Simplest check: is 193's own UI up at its Beryl lease .199 (or .193)?
UI UP = definitely NOT adopted (adopted beacons suppress mgmt, like 195 does).
UI DOWN = possibly adopted (but Beryl-side strict parse already says not adopted)."""
import os, sys
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
for host in ["192.168.8.199", "192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(host, "admin", PASS)
        r = n.login()
        if r:
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            print("%s : UI UP | workMode=%s root_info=%s rgw=%s beacons=%s"
                  % (host, wm, ms.get("root_info"),
                     [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])],
                     ms.get("beacon_detail")))
            break
        else:
            print("%s : UI reachable, admin login FAILED (%s)" % (host, str(r)[:60]))
    except Exception as ex:
        print("%s : unreachable" % host)
print("\nVERDICT: UI UP -> 193 running standalone (green as its OWN root, not Beryl-adopted).")
print("          UI DOWN -> check Beryl conn_map radios (strict parse said 0 = not adopted either way).")

