"""Read-only: confirm the Nokia is a *managed* Beryl agent, and check regression."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
def run(name, cmd, to=40):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:2500] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:300])
    print()

run("agents", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1")
run("sec_obj1", "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.1.IEEE1905Security 2>&1 | head -25")
run("sec_obj2", "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.2.IEEE1905Security 2>&1 | head -25")
run("sec_base", "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.IEEE1905Security 2>&1 | head -25")
# Does the Nokia's radio now advertise Beryl's SSID as managed?
run("nokia_ssid_via_wlan", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>&1 | grep -A3 'e0:1f:2b' | head -20")
# Regression
run("regression",
    "ping -c1 -W1 192.168.8.193 >/dev/null 2>&1 && echo 193-ALIVE || echo 193-DEAD; "
    "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-ALIVE || echo 195-DEAD; "
    "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-DEAD")

b.close()
