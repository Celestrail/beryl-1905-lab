"""Post-reboot enrollment check: conn_map radios, 193 UI root_info, i1905d log."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A10 'ac:8f:a9'", timeout=25)
print("=== conn_map 193 ===")
print(out.strip() or "(bare/missing)")

rc, out, err = b.run("logread | grep -iE 'i1905d|mpc|ieee1905' | tail -15", timeout=20)
print("=== recent i1905d log ===")
print(out.strip() or "(no i1905d log lines)")
b.close()

# 193's own view (may need a retry as it settles)
time.sleep(30)
for host in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            st = n.get("mesh_status_web_app.cgi")
            print("\n=== 193 UI @%s ===" % host)
            print("workMode:", wm)
            print("root_info:", st.get("root_info"))
            print("beacons:", st.get("beacon_detail"))
            break
        else:
            print("%s: up, admin login failed" % host)
    except Exception:
        pass
print("DONE")

