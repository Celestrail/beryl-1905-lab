"""Tail: 193 (Device 3) radios/clients + its new IP + regression. Read-only."""
import os, sys, re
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

cm = run("conn_map", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null")
# print only from Device[3] onward
idx = cm.find("Device[3]")
print("---- Device[3] block ----")
print(cm[idx:] if idx != -1 else "(Device[3] not found)")
print()

# new IP of 193 (its physical MAC) + 195
run("leases", "cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -iE 'MAC_17|MAC_24'")
run("arp", "ip neigh 2>/dev/null | grep -iE 'MAC_17|MAC_24'")

# client-steering counts per managed radio
for m in re.finditer(r'RADIO\[\d+\]: mac: ([0-9a-f:]+), ch: \d+.*?(?=RADIO\[|Device\[|\Z)', cm, re.S):
    block = m.group(0)
    mac = m.group(1)
    n = len(re.findall(r'CLIENT\[\d+\]', block))
    print("   radio %-14s -> %d client(s)" % (mac, n))
print()

run("regress", "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")

b.close()

