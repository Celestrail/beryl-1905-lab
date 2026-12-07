"""Post-deep-factory monitor: 193 UI state + Beryl-side adoption. Runs ~4 min."""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
print("Phase A: waiting for 193 UI at 192.168.18.1 (up to 24 x 10s)...")
ui = None
for i in range(24):
    time.sleep(10)
    try:
        n = Beacon2("192.168.18.1", "admin", PASS)
        if n.login():
            ui = n
            print("UI up after ~%ds, login OK" % ((i + 1) * 10))
            break
        else:
            print("attempt %d: UI up but admin login FAILED (post-reset creds?)" % (i + 1))
    except Exception:
        pass
if ui:
    try:
        print("workMode:", ui.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    except Exception as ex:
        print("workMode ERR:", str(ex)[:80])
    try:
        st = ui.get("mesh_status_web_app.cgi")
        print("root_info:", st.get("root_info"), "| beacons:", st.get("beacon_detail"))
    except Exception as ex:
        print("mesh_status ERR:", str(ex)[:80])
else:
    print("UI not up yet after 4 min")

print("\nPhase B: Beryl-side adoption check")
try:
    b = BerylSSH()
    rc, out, err = b.run("ip -o -4 neigh | grep -i 'MAC_17'", timeout=15)
    print("193 v4 lease:", out.strip() or "(none)")
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map -o json 2>/dev/null | grep -oE '\"mac\": \"[a-f0-9:]{17}\"|Device\\[[0-9]\\]'", timeout=20)
    print("conn_map:", out.strip() or "(none)")
    rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -4", timeout=15)
    print("193 dhcp log:", out.strip() or "(no dhcp from 193)")
    b.close()
except Exception as ex:
    print("beryl check ERR:", str(ex)[:120])
print("\nDONE")


