"""READ-ONLY: discover the exact primitive to disable 195's (Device.2) radios + confirm 195 current
client count + 193 backhaul-is-through-195 fact. No destructive action.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=25):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:1100] or "(empty)")
    print()

run("195 current clients on Beryl",
    "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/e0:1f:2b/{f=1} f&&/CLIENT\[/{c++} f&&/Device\\[3/{exit} END{print c+0\" client entries under 195\"}'")

# 195 sub-objects
run("195 (Device.2) sub-objects",
    "ubus list 2>/dev/null | grep 'Network.Device.2' | grep -v 'Device.2$'")

# discover real method names on the RADIO object (bogus call -> method list / 'not found' with names)
run("Device.2.RADIO.1 methods (bogus call)",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.2.RADIO.1' __bogus__ 2>&1 | head -20")

# prplmesh_cli may expose per-agent radio off; check its help + any 'ap'/'radio' subcommands
run("prplmesh_cli set/enable commands",
    "/opt/prplmesh/bin/prplmesh_cli 2>&1 | grep -iE 'set_|enable|disable|radio|ap_|off|stop' | head -30")

# Does i1905d ODL define a 'used'/disable property on radios?
run("radio ODL 'used'/disable fields",
    "grep -riE 'used|disable|radio' /opt/prplmesh/config/controller/odl/radio.odl 2>/dev/null | head -20")

b.close()
print("DONE")
