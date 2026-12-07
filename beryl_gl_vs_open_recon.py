"""Reconcile: GL web shows Node_b3:81 (195) OFFLINE but open prplmesh says Agents=2.
[1] gl-mesh topology via RPC (what the web renders)
[2] gl-mesh status: node_add_status / onbd_scan_status / onbd_code
[3] /proc/gl-black_white_list/mesh_node + mesh_node frontend state
[4] beerocks: which 2 agents does the open controller actually list (MACs)
[5] beerocks_controller.log: what happened after adoption (config push? onbd code?)
Read-only."""
import os, sys, json, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

def rpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")

print("== [1] gl-mesh topology (the web's data source) ==")
try:
    topo = rpc("get_topology", {})
    print(json.dumps(topo, indent=1)[:1500])
except Exception as e:
    print("topology RPC ERR", str(e)[:100])

print("\n== [2] gl-mesh status ==")
try:
    st = rpc("status", {})
    slim = {k: v for k, v in (st or {}).items() if k in
            ("initialized", "node_add_status", "onbd_scan_status", "onbd_code",
             "cntr_mac", "almac", "wps")}
    print(json.dumps(slim, indent=1))
except Exception as e:
    print("status ERR", str(e)[:100])

print("\n== [3] mesh_node lists ==")
print("black_white mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node 2>/dev/null") or "(empty)")
print("black_white list:", bsh("cat /proc/gl-black_white_list/list 2>/dev/null") or "(empty)")
print("i1905d eth1 neighbours:", bsh("ubus call i1905d ifaces 2>&1 | grep -aA5 'eth1' | head -8"))

print("\n== [4] open controller: WHO are the 2 agents? ==")
print(bsh("timeout 15 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=20)[:400])
# agent list via beerocks_cli
print(bsh("timeout 15 /opt/prplmesh/bin/beerocks_cli 'controller' 2>&1 | head -30", t=20))
print("-- AMX Agent.Info objects (per-agent) --")
print(bsh("ubus list 2>/dev/null | grep -a 'Agent' | head -15"))

print("\n== [5] beerocks controller log: post-adopt activity ==")
print(bsh("tail -200 /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | grep -aiE 'e0:1f:2b|onboard|code|wsc|config|agent' | tail -25"))

b.close()
print("\nDONE")

