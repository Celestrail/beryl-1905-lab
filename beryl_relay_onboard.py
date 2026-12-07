"""Open Beryl's RELAYED onboarding window (isRelay=true) so agents incl. 195 relay WPS to 193."""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
PW = os.environ.get("GLPW", "__GLPW__")

# 1) Is 193 still L2-reachable on Beryl after PC cable removal?
rc, out, err = b.run("ip -o -6 neigh | grep -i 'MAC_17'", timeout=15)
print("193 L2 on br-lan:", out.strip() or "(GONE - no backhaul into Beryl)")

# 2) Pre state: gl-mesh wps + i1905d agents
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'", timeout=15)
print("i1905d agents (pre):", out.strip() or "?")

# 3) GL status pre
G.login("root", PW)
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(PW, ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
ms = G.rpc("call", [sid, "mesh", "get_status", {}])
print("GL wps (pre):", json.dumps(ms.get("result", {}).get("wps", [])))

# 4) Fire relayed WPS on every WPS object
for obj in ["WiFi.AccessPoint.1.WPS", "WiFi.AccessPoint.2.WPS", "WiFi.AccessPoint.WPS"]:
    rc, out, err = b.run("ubus call %s InitiateWPSPBC '{\"isRelay\": true}'" % obj, timeout=15)
    print("ubus %s -> %s %s" % (obj, out.strip(), (err.strip()[:80] if err.strip() else "")))

# 5) Confirm window open
import time
time.sleep(3)
ms = G.rpc("call", [sid, "mesh", "get_status", {}])
print("GL wps (post):", json.dumps(ms.get("result", {}).get("wps", [])))
b.close()


