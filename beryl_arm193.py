"""Armed for 193 onboarding: Beryl onboarding window + monitor until 193 has v4 + radios + clients.
   Safe: 195 untouched. Run AFTER 193 shows yellow AND after Beryl onboarding window confirmed active.
"""
import os, sys, time, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:140])
    print()
    return out

# Beryl onboarding state (the rotating GL code + wps window + node_add_status)
run("onbd_state", "ubus call gl-mesh status 2>/dev/null | tr -d '\\\\' | grep -iE 'onbd|wps|node_add|remain|code|initialized'")

# monitor loop until 193 is fully operational
def snap():
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
    d3 = cm[cm.find("Device[3]"):]
    d3 = d3.split("Device[4]")[0]
    nr = len(re.findall(r'RADIO\[\d+\]: mac:', d3))
    nc = len(re.findall(r'CLIENT\[\d+\]', d3))
    rc, neigh, _ = b.run("ip -o neigh 2>/dev/null | grep -i 'MAC_17'", timeout=20)
    v4 = "192.168.8" in neigh
    rc, st, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null", timeout=20)
    agents = json.loads(st).get("Controller", {}).get("Agents connected", "?") if st else "?"
    # 195 stability
    rc, c195, _ = b.run(
        "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/Device\\[2\\]/{f=1} f{print} /Device\\[3\\]/{f=0}' | grep -c 'CLIENT\\['",
        timeout=20)
    return agents, v4, nr, nc, c195.strip()

for i in range(14):
    agents, v4, nr, nc, c195 = snap()
    print("[t+%ds] agents=%s 193_v4=%s 193_radios=%d 193_clients=%d | 195_clients=%s"
          % (i * 20, agents, v4, nr, nc, c195))
    if v4 and nr >= 2:
        print(">>> 193 operational under Beryl (v4 + 2 radios). clients=%d" % nc)
        break
    time.sleep(20)

run("regress",
    "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; "
    "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")
b.close()

