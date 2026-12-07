"""Re-measure 193 state + pull the 195 join precedent from session records. Bounded, read-only, 195 untouched."""
import os, sys, re, json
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

# A) any DHCP activity from 193's MAC families since the reset (ac:8f:a9 / e0:1f:2b are the beacon OUIs)
run("dhcp_all", "logread 2>/dev/null | grep -iE 'dnsmasq-dhcp' | grep -iE 'ac:8f:a9|e0:1f:2b' | tail -20")
run("dhcp_recent", "logread 2>/dev/null | grep -iE 'DHCPDISCOVER|DHCPOFFER' | tail -10")

# B) current neigh + lease snapshot for both beacons
run("neigh", "ip -o neigh 2>/dev/null | grep -iE 'MAC_17|MAC_24'")
run("leases", "cat /etc/dnsmasq.leases 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b'")

# C) agent count + 193 (Device 3) radio/client state
run("agents", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1 | grep -oE 'Agents connected.*' | head -1")
run("d3", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/Device\\[3\\]/{f=1} f{print} /Device\\[4\\]/{f=0}' | head -20")

b.close()

