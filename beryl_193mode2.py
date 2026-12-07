"""Diagnose 193's mode + reachability so I can flip it to AP-Bridge (agent). Read-only, 195 untouched.
   From Beryl (shares br-lan) sweep 192.168.8.x:443 for Nokia mgmt, read 1905 sec obj, check rogue RAs.
"""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
from nokia_beacon2 import Beacon2  # noqa

b = BerylSSH()
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:150])
    print()
    return out

# 1) Is 193's mgmt reachable on ANY br-lan address? Beryl can reach br-lan directly (unlike the PC).
run("beryl_443_sweep",
    "for o in $(seq 2 254); do ip=192.168.8.$o; "
    "timeout 1 bash -c 'echo > /dev/tcp/$ip/443' 2>/dev/null && echo \"OPEN-443 $ip\"; done; echo sweep-done")

# 2) What does Beryl's 1905 security object say about Device 3 (193)?
run("sec_dev3",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security' 2>&1 | head -30")
run("sec_dev2",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.2.IEEE1905Security' 2>&1 | head -30")

# 3) Rogue-gateway / RA risk: is 193 pushing IPv6 RAs onto Beryl's LAN?
run("ra_check",
    "ip -6 neigh 2>/dev/null | grep -i 'MAC_17'; echo ---routes---; "
    "ip -6 route 2>/dev/null | grep -iE 'fe80::ae8f|ac:8f:a9|default' | head; "
    "echo ---radvproc---; ps 2>/dev/null | grep -iE 'radvd|adv' | grep -v grep | head")

b.close()


