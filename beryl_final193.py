"""Final: per-agent state, 193's new IP, and client-steering proof. Read-only."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, to=35):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()
    return out

# 1) per-agent operational state + radio/SSID detail for all three
cm = run("conn_map_full", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null")
for line in cm.splitlines():
    if "Device[" in line or "RADIO[" in line or "VAP[" in line or "LinkType" in line:
        print("   ", line.rstrip())
print()

# 2) find the NEW IP of the 3rd agent (193, mac MAC_17) via Beryl DHCP leases + ARP
run("leases_beacons", "cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -iE 'MAC_17|MAC_24' ")
run("arp_beacons", "ip neigh 2>/dev/null | grep -iE 'MAC_17|MAC_24'")

# 3) client count currently offloaded to the two Nokia radios (steering proof)
import re
n_clients = len(re.findall(r'CLIENT\[\d+\]', cm))
print("total clients shown offloaded to managed radios in conn_map: %d" % n_clients)

# 4) regression
run("regress", "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")

b.close()

