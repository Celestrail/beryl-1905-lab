"""Drive Beryl's GL mesh via the PROVEN form from gl_mesh2.py: call [sid, module, method, params].
   Enumerate action methods that open the Multi-AP WPS / onboarding window, then open it.
   193 is yellow now. 195 untouched.
"""
import os, sys, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gl_router as G

G.login("root", os.environ.get("GLPW", "__GLPW__"))
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
print("sid:", sid[:8])

def call(func, params=None):
    r = G.rpc("call", [sid, "mesh", func, params or {}])
    if "error" in r:
        return {"_err": r["error"]}
    return r.get("result", r)

# current status
print("==== mesh.get_status ====")
print(json.dumps(call("get_status"), indent=1)[:1400])
print()

# action methods that likely open the WPS/onboarding window (GL vendor + standards names)
actions = [
    "start_onboarding", "start_wps", "wps", "start_multi_ap_wps", "multi_ap_wps",
    "start_join", "start_scan", "trigger_scan", "start_node_add", "node_add",
    "add_node", "onboard", "open_onboarding", "start_onboard",
    "get_onboarding", "get_wps_status", "get_wps",
]
print("==== mesh action probe ====")
for a in actions:
    r = call(a)
    err = r.get("_err") if isinstance(r, dict) else None
    errtxt = str(err) if err else ""
    found = ("not found" in errtxt.lower()) or (err is not None)
    print("%-22s %s" % (a, "LIVE -> " + json.dumps(r)[:140] if not found else "no"))

