"""Read 193's i1905 device object: what methods/data does Beryl actually see for it?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=20):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:900] or "(empty)")
    print()

# Device.3 = 193 (MAC_17). Call base object -> data dump
run("Device.3 get (raw data)",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3' 2>&1 | head -40")
run("Device.3 IEEE1905Security usage dump",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security' 2>&1 | head -25")
# Compare with a known-working agent: Device.2 = 195
run("Device.2 (195) get (raw data)",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.2' 2>&1 | head -40")

# Also: does i1905d log exist anywhere (not just logread ring)?
run("i1905d/mesh log files",
    "ls -la /var/log/ 2>/dev/null | grep -iE 'i1905|mesh|prpl|mpc'; "
    "ls -la /opt/prplmesh/ 2>/dev/null | head")
b.close()
print("DONE")

