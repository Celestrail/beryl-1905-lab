"""Decisive read: is 193 doing DHCP to Beryl (agent/bridge) or standalone (route)? Bounded, read-only, 195 untouched."""
import os, sys, time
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

# DHCP server leases: has 193's MAC/any-new-MAC requested an address yet?
run("dnsmasq_lease",
    "cat /etc/dnsmasq.leases 2>/dev/null; echo ===; "
    "ubus call network.interface.lan status 2>/dev/null | grep -iE 'lease|ac:8f:a9' | head")

# GL client table: any new cable client that isn't the known 195?
run("cable_clients",
    "ubus call gl-mesh topology 2>/dev/null | grep -iE 'cable|mac' | head -40")

# Is 193's physical MAC asking for DHCP? (dnsmasq log / recent leases)
run("dhcp_recent",
    "logread 2>/dev/null | grep -iE 'ac:8f:a9:fa:82|dhcp' | tail -20; echo ===; "
    "ip -o neigh 2>/dev/null | grep -i 'MAC_17'")

# agent association detail from i1905d for device 3
run("i1905_dev3",
    "ubus call X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security getAssociationInfo 2>&1 | head -20")

b.close()

