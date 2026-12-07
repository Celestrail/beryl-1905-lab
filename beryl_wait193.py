"""Wait for 193 to finish onboarding: re-sample up to ~120s, stop when it has v4 + radios."""
import os, sys, time, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def check():
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
    d3 = cm[cm.find("Device[3]"):] if "Device[3]" in cm else ""
    radios = re.findall(r'RADIO\[\d+\]: mac: ([0-9a-f:]+)', d3)
    clients = len(re.findall(r'CLIENT\[\d+\]', d3))
    rc2, arp, _ = b.run("ip -o neigh 2>/dev/null | awk '{print $1,$3,$5}' | grep -i 'MAC_17'", timeout=20)
    has_v4 = any(re.match(r'192\.168', l.split()[0]) for l in arp.splitlines() if l)
    rc3, st, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null", timeout=20)
    agents = json.loads(st).get("Controller", {}).get("Agents connected") if st else "?"
    return agents, has_v4, len(radios), clients, arp.strip()

for i in range(8):
    agents, has_v4, nr, nc, arp = check()
    print("[t+%ds] agents=%s 193_v4=%s 193_radios=%d 193_clients=%d :: %s"
          % (i * 15, agents, has_v4, nr, nc, arp.replace("\n", " | ") or "(no arp yet)"))
    if has_v4 and nr >= 2:
        print("193 fully up: has IPv4 + 2 radios + serving clients")
        break
    time.sleep(15)

b.close()

