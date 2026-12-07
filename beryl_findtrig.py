"""Locate Beryl's onboarding TRIGGER in the GL SDK call-namespace + dump 193's 1905 security obj. Bounded."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:150])
    print()
    return out

# gl-mesh has a 'status' method (returned onbd_code/node_add_status earlier). Confirm + get its method names.
run("mesh_status", "ubus call gl-mesh status 2>&1 | head -40")

# The status shows node_add_status -> implies an add_node method. Probe the likely triggers:
for m in ["add_node","node_add","add_agent","start_onboarding","onboarding_start","wps_start","start_wps_assoc","assoc","join","associate"]:
    run("try gl-mesh %s" % m, "ubus call gl-mesh %s 2>&1 | head -3" % m)

# gl-mesh method names: dump the ubus object descriptor (methods map) via the device's json descriptor file if present
run("mesh_desc", "cat /usr/bin/mods/gl/*.json 2>/dev/null | head -c 400; echo; ls /usr/bin/mods/gl/ 2>/dev/null | head")

# 193's 1905 security object - try status/descriptor methods
run("sec3_status", "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security' status 2>&1 | head -20")
run("sec3_empty", "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security' 2>&1 | head -25")

b.close()
