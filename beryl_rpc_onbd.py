import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

# RPC-side: enumerate mesh module methods via a bad call -> error lists valid methods
G.login("root", os.environ.get("GLPW", "__GLPW__"))
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

def call(mod, m, p=None):
    r = G.rpc("call", [sid, mod, m] + ([p] if p is not None else []))
    return r.get("result", r.get("error"))

# 1) try a bogus method to get the "valid methods" error list
for mod in ("mesh", "onbd_controller", "i1905"):
    print("=== %s._bogus ->" % mod, json.dumps(call(mod, "_bogus"))[:400])

# 2) candidate onboarding triggers (the ones that actually exist per prior probing)
cands = [
    ("mesh", "get_status"),
    ("mesh", "get_wps_status"),
    ("mesh", "trigger_onboard"),
    ("mesh", "start_onboard"),
    ("mesh", "onboard"),
    ("mesh", "set_onboard_code"),
    ("mesh", "start_search"),
    ("mesh", "search"),
    ("mesh", "onbd_search"),
    ("mesh", "start_wps"),
    ("mesh", "get_topology"),
    ("mesh", "get_neighbors"),
    ("mesh", "get_node_list"),
    ("onbd_controller", "onb_status"),
    ("onbd_controller", "onb_trigger"),
    ("onbd_controller", "onb_search"),
]
print("\n=== probe candidates ===")
for mod, m in cands:
    p = {} if m in ("get_status","get_wps_status","get_topology","get_neighbors","get_node_list","onb_status") else None
    try:
        r = call(mod, m, p)
        s = json.dumps(r)
        ok = "EXISTS" if (isinstance(r,(dict,list)) and "not found" not in s.lower() and "invalid" not in s.lower()) else "no"
        print("%-28s %s %s" % (mod+"."+m, ok, s[:150]))
    except Exception as e:
        print("%-28s ERR %s" % (mod+"."+m, str(e)[:80]))
print("DONE")

