"""Watch 193's mesh pair formation after the add (root should flip to 195, beacons=1)."""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.8.193"

for i in range(8):
    time.sleep(15)
    try:
        n = Beacon2(HOST, "admin", PASS)
        if n.login():
            st = n.get("mesh_status_web_app.cgi")
            ri = st.get("root_info")
            bd = st.get("beacon_detail")
            be = st.get("beaconEntries")
            print("[%d] root_info=%s beacons=%s entries=%s" % (i, ri, bd, be))
            if bd:
                print("PAIR FORMED: 193 lists a beacon -> root should now be 195")
                break
        else:
            print("[%d] UI up, admin FAIL" % i)
    except Exception as ex:
        print("[%d] 193 UI unreachable: %s" % (i, str(ex)[:60]))
        break
print("WATCH DONE")

