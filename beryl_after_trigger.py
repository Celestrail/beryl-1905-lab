"""Post-trigger state: is 193 now AP_Bridge? Did Beryl adopt it (lease/conn_map/radios)?"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
time.sleep(45)  # let it settle / come back up

print("--- 193 UI ---")
try:
    n = Beacon2("192.168.18.1", "admin", PASS)
    if n.login():
        print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        st = n.get("mesh_status_web_app.cgi")
        print("root_info:", st.get("root_info"))
        print("beacons:", st.get("beacon_detail") or st.get("beaconEntries"))
    else:
        print("UI up but admin login FAILED")
except Exception as ex:
    print("193 unreachable:", str(ex)[:80])

print("\n--- Beryl side ---")
b = BerylSSH()
for cmd, label in [
    ("ip -o -4 neigh | grep -i 'MAC_17'", "193 v4 lease"),
    ("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -4", "193 dhcp"),
    ("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -B1 -A3 'ac:8f:a9'", "conn_map 193"),
    ("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'", "agents"),
]:
    rc, out, err = b.run(cmd, timeout=20)
    print(label + ":", out.strip() or "(none)")
b.close()
print("\nDONE")


