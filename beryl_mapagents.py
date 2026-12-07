"""Cleanly map the 3rd agent: conn_map + topology + DHCP leases, in pure python (no PS inline quotes)."""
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

# 1) conn_map shows every managed device + radios + SSID
cm = run("conn_map", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>&1")

# 2) topology via ubus -> parse in python
top_raw = run("topology_raw", "ubus call gl-mesh topology 2>/dev/null")
try:
    d = json.loads(top_raw)
    print("==== topology son_nodes (parsed) ====")
    for s in d.get("son_nodes", []):
        print("  %-16s mac=%-18s online=%-5s ip=%-15s model=%s" % (
            s.get("hostname"), s.get("mac"), s.get("online"), s.get("ip"), s.get("model")))
    print()
except Exception as e:  # noqa: BLE001
    print("topology parse:", e)

# 3) DHCP leases for the two Nokia beacon MAC families
run("leases", "cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -iE 'e0:1f:2b|ac:8f:a9' ")

# 4) Beryl ARP table for the beacon MACs (their current L2 presence)
run("arp", "ip neigh 2>/dev/null | grep -iE 'e0:1f:2b|ac:8f:a9|e2:1f:2b'")

b.close()
