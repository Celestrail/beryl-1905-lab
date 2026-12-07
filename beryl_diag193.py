"""Diagnose 193's wire state on Beryl: is its link up at all? which port? did it re-present as agent?
   Bounded commands, no recursive grep, short timeouts.
"""
import os, sys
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

# 1) every Beryl LAN/copper port link + carrier (which port 193/195 are physically on)
run("port_links",
    "for i in /sys/class/net/eth*; do if [ -d $i ]; then "
    "echo \"$i carrier=$(cat $i/carrier 2>/dev/null) speed=$(ethtool $i 2>/dev/null | grep -i speed | head -1)\"; fi; done; "
    "echo ---; ip -o link show | grep -E 'UP|DOWN' | head")

# 2) ARP / neigh on br-lan for the two beacon physical MACs + backhaul MACs
run("arp_becons",
    "ip -o neigh 2>/dev/null | grep -iE 'MAC_17|MAC_24|e2:1f:2b' ; "
    "echo ---brif---; brctl show br-lan 2>/dev/null | tail -6")

# 3) gl-mesh / i1905 log tail for agent-association activity around 193
run("mesh_log",
    "tail -n 40 /var/log/gl-mesh/*.log 2>/dev/null | grep -iE 'ac:8f:a9|agent|associat|onboard|193' | tail -20; "
    "echo ---syslog---; logread 2>/dev/null | grep -iE 'MAC_17|ieee1905|i1905' | tail -15")

# 4) is 193 reachable on ANY .8.x now? sweep the two most likely fresh-lease ranges quickly
run("sweep",
    "for ip in $(seq 192.168.8.190 4) $(seq 192.168.8.245 9); do "
    "  ping -c1 -W0.3 $ip >/dev/null 2>&1 && echo \"LIVE $ip\"; done; echo sweep-done")

b.close()

