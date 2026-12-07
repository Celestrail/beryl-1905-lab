"""Check 193 adoption state + try GL nudge."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
import gl_router as G, hashlib

b = BerylSSH()

# 1) Does 193 have a Beryl v4 lease?
rc, out, err = b.run(
    "ip -o neigh | grep -iE '192\\.168\\.' | grep -i 'ac:8f:a9'",
    timeout=15)
print("193 v4 neigh:", out.strip() or "(no v4 — only link-local, no Beryl DHCP lease yet)")

rc, out, err = b.run(
    "logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -5",
    timeout=15)
print("193 DHCP log:", out.strip() or "(no DHCP activity from 193)")

# 2) GL onboarding state
try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

    # GL mesh status — look at wps, node_add, onbd_scan
    ms = G.rpc("call", [sid, "mesh", "get_status", {}])
    result = ms.get("result", {})
    for k in ["wps", "node_add_status", "onbd_scan_status", "onbd_code"]:
        v = result.get(k)
        if v:
            print("GL mesh.%s = %s" % (k, json.dumps(v)[:200]))
        else:
            print("GL mesh.%s = (empty)" % k)

    # Try GL-side adoption: set_config with 193's MAC
    # First see what set_config accepts
    print("\n--- trying GL adoption of 193 ---")
    # Check if there's a specific adopt/join method
    for method in ["node_add", "adopt", "join", "add_node", "onboard"]:
        try:
            r = G.rpc("call", [sid, "mesh", method, {"mac": "MAC_17"}])
            print("mesh.%s ->" % method, json.dumps(r.get("result", r.get("error")))[:200])
        except Exception as e:
            print("mesh.%s: %s" % (method, str(e)[:80]))
except Exception as ex:
    print("GL RPC:", type(ex).__name__, str(ex)[:160])

b.close()


