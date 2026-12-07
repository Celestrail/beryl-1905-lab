"""Round 2 patient monitor for 193: track link-local->v4, radio sync, clients, and 195 stability."""
import os, sys, time, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def grab():
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
    d3 = cm[cm.find("Device[3]"):] if "Device[3]" in cm else ""
    d3 = d3.split("Device[4]")[0]
    radios = re.findall(r'RADIO\[\d+\]: mac: ([0-9a-f:]+)', d3)
    clients = len(re.findall(r'CLIENT\[\d+\]', d3))
    # 195 client count (stability)
    d2 = cm[cm.find("Device[2]"):]
    d2 = d2.split("Device[3]")[0] if "Device[3]" in d2 else d2
    c195 = len(re.findall(r'CLIENT\[\d+\]', d2))
    # 193 state: link-local present? any v4?
    rc, neigh, _ = b.run("ip -o neigh 2>/dev/null | grep -i 'MAC_17'", timeout=20)
    rc, st, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null", timeout=20)
    agents = json.loads(st).get("Controller", {}).get("Agents connected", "?") if st else "?"
    # mesh log for 193 association progress
    rc, lg, _ = b.run("logread 2>/dev/null | grep -iE 'ac:8f:a9|ieee1905|i1905d|1905' | tail -12", timeout=20)
    return agents, len(radios), clients, c195, neigh.strip(), lg.strip()

for i in range(8):
    agents, nr, nc, c195, neigh, lg = grab()
    has_v4 = "192.168.8" in neigh
    print("[t+%ds] agents=%s 193_r=%d 193_clients=%d 195_clients=%d 193_v4=%s 193_neigh=%s"
          % (i * 20, agents, nr, nc, c195, has_v4, (neigh or "(none)").split("\n")[0]))
    if lg:
        print("    mesh-log:", lg.split("\n")[0][:110])
    if has_v4 and nr >= 2:
        print("DONE: 193 fully operational (v4 + radios + clients)")
        break
    time.sleep(20)

rc, reg, _ = b.run(
    "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; "
    "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X", timeout=25)
print("regression:", reg.strip())
b.close()

