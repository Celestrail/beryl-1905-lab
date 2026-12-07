"""Poll Beryl after 193 reset: watch for a 3rd agent to appear + regression checks."""
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def sample(tag):
    rc, out, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1", to=30)
    try:
        d = json.loads(out)
        agents = d["Controller"]["Agents connected"]
    except Exception:
        agents = "?"
    _, top, _ = b.run("ubus call gl-mesh topology 2>/dev/null", to=30)
    nodes = []
    try:
        for s in json.loads(top).get("son_nodes", []):
            nodes.append("%s(%s) online=%s" % (s.get("hostname"), s.get("mac"), s.get("online")))
    except Exception:
        pass
    _, reg, _ = b.run(
        "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-X; "
        "ping -c1 -W1 192.168.8.193 >/dev/null 2>&1 && echo 193-OK || echo 193-x; "
        "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X", to=30)
    print("[%s] agents=%s | %s | %s" % (tag, agents, "; ".join(nodes) or "no-son", reg.replace("\n", " ")))

for i in range(8):
    sample("t+%ds" % (i * 20))
    time.sleep(20)

b.close()
