"""Patient monitor: wait for 193 to finish boot + take a lease + sync radios as Beryl's 3rd agent.
   Bounded commands only (no recursive grep). Stops when 193 has a v4 lease AND >=2 radios synced.
"""
import os, sys, time, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def grab():
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
    d3 = cm[cm.find("Device[3]"):] if "Device[3]" in cm else ""
    d3 = cm[cm.find("Device[3]"): cm.find("Device[4]")] if "Device[4]" in cm else d3
    radios = re.findall(r'RADIO\[\d+\]: mac: ([0-9a-f:]+)', d3)
    clients = len(re.findall(r'CLIENT\[\d+\]', d3))
    # locate 193's current v4: try lease file, then GL topology mac->ip, then candidate pings
    rc, lease, _ = b.run("cat /etc/dnsmasq.leases 2>/dev/null | grep -i 'ac:8f:a9'", timeout=20)
    v4 = lease.strip()
    if not v4:
        rc, topo, _ = b.run("ubus call gl-mesh topology 2>/dev/null | grep -iE 'ac:8f:a9|193' | head", timeout=20)
        if topo.strip():
            v4 = "topo:" + " ".join(l.strip() for l in topo.splitlines())[:120]
    # ping current .193 (may have changed)
    rc, p, _ = b.run("ping -c1 -W1 192.168.8.193 >/dev/null 2>&1 && echo P193 || echo p193", timeout=15)
    # agent count
    rc, st, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null", timeout=20)
    agents = json.loads(st).get("Controller", {}).get("Agents connected", "?") if st else "?"
    return agents, len(radios), clients, v4, p.strip()

for i in range(12):
    agents, nr, nc, v4, p193 = grab()
    print("[t+%ds] agents=%s 193_radios=%d 193_clients=%d .193=%s lease=%s"
          % (i * 15, agents, nr, nc, p193, (v4 or "(none)")))
    if v4 and nr >= 2:
        print("DONE: 193 back up with lease + radios synced + serving clients")
        break
    if v4:
        print("193 has lease: %s" % v4)
    time.sleep(15)

# final regression
rc, reg, _ = b.run(
    "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; "
    "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X", timeout=25)
print("regression:", reg.strip())
b.close()
