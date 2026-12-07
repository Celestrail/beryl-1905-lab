"""Read-only: check Nokia 195's registration state in Beryl's mesh + radio management."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
def run(name, cmd, to=40):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    if out.strip():
        print(out[:3000])
    if err.strip():
        print("ERR:", err[:400])
    print()

# Full topology with all fields
run("topology_full", "ubus call gl-mesh topology 2>/dev/null")
# Is the Nokia registered or just discovered?
run("node_status", "ubus call gl-mesh status 2>/dev/null")
# Beryl's wireless: is it managing Nokia radios?
run("wifi_status", "ubus call network.wireless get_status 2>/dev/null | head -60")
# 1905 security objects (onboarding state)
run("1905sec", "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.IEEE1905Security get_security_status 2>/dev/null; "
               "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.IEEE1905Security status 2>/dev/null; "
               "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.IEEE1905Security 2>&1 | head -40")
# prplmesh CLI: is the Nokia registered as an AP?
run("prplmesh_status", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | head -80")
run("prplmesh_show_ap", "/opt/prplmesh/bin/prplmesh_cli -c show_ap 2>/dev/null | head -40")
run("prplmesh_conn_map", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | head -60")
# Beryl's log for 1905 association events
run("1905_log", "grep -aiE '1905|assoc|onboard|agent|ALCL|e0:1f' /var/log/messages 2>/dev/null | tail -30; "
                "cat /var/log/gl-mesh/gl-mesh.log 2>/dev/null | grep -aiE 'assoc|onboard|ALCL|e0:1f|candidate' | tail -30")

b.close()
