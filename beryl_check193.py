"""Post-ethernet-disconnect state: is 193 now cleanly on Beryl LAN? Does i1905d see it?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, out, err = b.run("ip -o neigh | grep -i ac:8f:a9", timeout=15)
print("ARP 193:", out.strip() or "(not found)")

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE 'Agents connected.: [0-9]+'", timeout=15)
print("i1905d agents:", out.strip() or "(none)")

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map -o json 2>/dev/null | grep -oE 'mac.: [a-f0-9:]{17}'", timeout=15)
print("conn_map MACs:", out.strip() or "(none)")

rc, out, err = b.run("logread | grep -iE 'dnsmasq|prplmesh|gl-mesh' | tail -8", timeout=15)
print("recent mesh/dhcp log:")
print(out.strip() or "(nothing)")
b.close()
