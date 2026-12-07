"""Open Beryl's Multi-AP WPS window via the real ODL method: InitiateWPSPBC on the prplware WPS object.
   Then verify node_add_status/wps goes active. 193 is yellow. 195 untouched.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()
    return out

# 1) find every WPS-bearing ubus object on Beryl
run("ubus_wps_objs", "ubus list 2>/dev/null | grep -iE 'WPS|Controller|WiFi'")

# 2) call InitiateWPSPBC on each WPS object (try isRelay false first, then true)
#    base device object + numbered child objects
for obj in [
    "X_PRPLWARE-COM_WiFiController.Network.Device.WPS",
    "X_PRPLWARE-COM_WiFiController.Network.Device.1.WPS",
    "X_PRPLWARE-COM_WiFiController.Network.Device.2.WPS",
    "X_PRPLWARE-COM_WiFiController.Network.Device.3.WPS",
]:
    for relay in ["false", "true"]:
        r = run("InitiateWPSPBC isRelay=%s on %s" % (relay, obj.split(".")[-1]),
                "ubus call '%s' InitiateWPSPBC '{\"isRelay\": %s}' 2>&1 | head -8" % (obj, relay))

# 3) verify the window actually opened: gl-mesh status wps/node_add fields
run("verify_open",
    "ubus call gl-mesh status 2>/dev/null | tr -d '\\\\' | grep -iE 'node_add|wps|onbd_scan'")

b.close()
