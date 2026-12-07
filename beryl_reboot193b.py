"""Reboot 193 (reboot_system CGI) to apply the beacon entry + re-elect root; then check both sides."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.8.193"

n = Beacon2(HOST, "admin", PASS)
print("login:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)
try:
    r = n.s.post("https://%s/reboot_web_app.cgi" % HOST, data="csrf_token=%s" % n.token, timeout=25)
    print("reboot resp:", r.status_code, r.text[:150])
except Exception as ex:
    print("reboot err:", str(ex)[:100])

print("waiting 100s for 193 to reboot...")
time.sleep(100)

# 193 side
ui = False
for host in [HOST, "192.168.18.1"]:
    try:
        n2 = Beacon2(host, "admin", PASS)
        if n2.login():
            st = n2.get("mesh_status_web_app.cgi")
            print("193@%s root_info:" % host, st.get("root_info"))
            print("193 beacon_detail:", st.get("beacon_detail"))
            print("193 beaconEntries:", st.get("beaconEntries"))
            ui = True
            break
    except Exception:
        pass
if not ui:
    print("193 UI not up yet on", HOST, "or 18.1")

# Beryl side
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9'", timeout=25)
print("\n193 in Beryl conn_map:\n" + (out.strip() or "(bare)"))
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A12 'e0:1f:2b'", timeout=25)
print("\n195 block in Beryl conn_map:\n" + out.strip()[:500])
b.close()
print("DONE")

