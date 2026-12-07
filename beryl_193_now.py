"""One bounded read: is 193 reachable now + its live is_rgwSerialNo / root_info / workMode.
Grounds whether a reset is needed to get 193 joinable again."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
up = False
for host in ["192.168.18.1", "192.168.8.193"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if not n.login():
            print("%s : UI up, admin login FAILED" % host); up = True; continue
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        st = n.get("mesh_status_web_app.cgi")
        rgw = st.get("is_rgwSerialNo")
        root = st.get("root_info")
        beac = st.get("beacon_detail")
        print("%s : workMode=%s  is_rgwSerialNo=%s  root_info=%s  beacons=%s"
              % (host, wm, rgw, root, beac))
        up = True
        break
    except Exception as ex:
        print("%s : unreachable (%s)" % (host, str(ex)[:60]))
if not up:
    print("\n=> 193 UI DOWN on both .18.1 and .8.193. It booted into its locked role "
          "(mgmt suppressed). A physical reset to yellow is required to make it joinable "
          "and re-elect its root pointer.")
print("DONE")

