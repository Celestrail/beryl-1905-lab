"""Pin 193's new IP + per-agent operational state. Read-only, tolerant of missing lease file."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, to=35):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:180])
    print()
    return out

# ARP for the two physical beacon MACs (their current on-wire presence + L3)
run("arp", "ip neigh 2>/dev/null | grep -iE 'MAC_17|MAC_24'")

# GL.iNet DHCP lease stores (try common locations)
run("leases_gl", "cat /etc/ssl/ssl_cert/dnsmasq.leases 2>/dev/null; cat /tmp/dnsmasq.leases 2>/dev/null; find /var -maxdepth 4 -iname 'dnsmasq.leases' 2>/dev/null; find /etc -maxdepth 4 -iname '*.leases' 2>/dev/null")

# Is 193 reachable on any .8.0/24 address now? scan for its MAC via arp + route
run("arp_all8", "ip -o neigh 2>/dev/null | awk '{print $1,$3,$5}' | grep -iE 'MAC_17|MAC_24'")

# Per-agent 1905 operational state (GL vendor + prplmesh)
run("status_json", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null")

# GL mesh per-node (topology) - show each son node online/ip/state
run("topo", "ubus call gl-mesh topology 2>/dev/null")

# regression
run("regress", "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")

b.close()

