"""Tight read: (1) has 193's conn_map progressed? (2) 193's own root view via .8.193 UI. Decisive checkpoint."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()

# 1) 193 conn_map radios now
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9'", timeout=25)
print("=== 193 in Beryl conn_map (now) ===")
print(out.strip() or "(still bare)")
rc, out, err = b.run("grep -c 'AP_AUTOCONFIGURATION_RESPONSE' /var/log/i1905d.log 2>/dev/null", timeout=15)
print("total AP_AUTOCONFIG_RESPONSE pushed:", out.strip())
b.close()

# 2) 193's own view (root self-claim + does it see 195 as its root?)
for host in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            st = n.get("mesh_status_web_app.cgi")
            print("\n=== 193 own mesh_status @%s ===" % host)
            print("root_info:", st.get("root_info"))
            print("beacon_detail:", st.get("beacon_detail"))
            print("beaconEntries:", st.get("beaconEntries"))
            break
    except Exception:
        continue
    else:
        continue
print("DONE")

