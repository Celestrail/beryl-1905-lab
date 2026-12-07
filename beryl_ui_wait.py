"""Read 193's post-reboot state once its UI is back (retry loop), + wider i1905d log hunt on Beryl."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
ui = None
for i in range(18):  # up to ~6 min
    for host in ["192.168.8.193", "192.168.18.1"]:
        try:
            n = Beacon2(host, "admin", PASS)
            if n.login():
                ui = (host, n)
                break
        except Exception:
            pass
    if ui:
        break
    time.sleep(20)

if ui:
    host, n = ui
    try:
        print("=== 193 UI @%s ===" % host)
        print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        st = n.get("mesh_status_web_app.cgi")
        print("root_info:", st.get("root_info"))
        print("beacon_detail:", st.get("beacon_detail"))
        print("beaconEntries:", st.get("beaconEntries"))
    except Exception as ex:
        print("UI up but read err:", str(ex)[:100])
else:
    print("UI still unreachable after ~6 min on both 8.193 and 18.1")

print("\n=== Beryl i1905d / prplmesh logs (wider) ===")
b = BerylSSH()
rc, out, err = b.run("logread -e 2>/dev/null | grep -iE 'i1905d|prpl|1905' | tail -20", timeout=25)
print(out.strip() or "(logread: nothing)")
rc, out, err = b.run("grep -iE 'i1905|1905' /var/log/messages 2>/dev/null | tail -15; ls /var/log 2>/dev/null", timeout=20)
print(out.strip()[:600])
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9'", timeout=25)
print("\nconn_map 193 now:", out.strip() or "(bare)")
b.close()
print("DONE")

