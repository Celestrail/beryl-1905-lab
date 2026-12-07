"""Find the Beryl WPS/Multi-AP pairing OPEN trigger (wide method probe) + full wpslist. 193 yellow."""
import os, sys, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gl_router as G

G.login("root", os.environ.get("GLPW", "__GLPW__"))
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

def call(func, params=None):
    r = G.rpc("call", [sid, "mesh", func, params or {}])
    return r

# full wps list
w = call("get_wps_status")
print("==== get_wps_status (full) ====")
print(json.dumps(w, indent=1)[:1600])
print()

# wide probe of ACTION (write) method names
actions = [
    "open_wps", "start_wps_session", "wps_start", "set_wps", "trigger_wps",
    "start_wps_pairing", "begin_wps", "wps_open", "open_pairing", "start_pairing",
    "wps_add", "pair_node", "add_node_wps", "start_onboarding_wps",
    "set_onboard", "onboarding_start", "begin_onboarding", "open_onboard",
    "request_scan", "start_onbd_scan", "run_scan", "scan_agents",
    "mesh.wps", "mesh.start_wps", "mesh.open_wps", "mesh.add_node", "mesh.onboard",
    "set_config", "update", "reload", "reset_onboard", "renew_onboard_code",
    "set_onboard_code", "confirm_node_add", "accept_node", "approve_node",
]
print("==== wide action probe ====")
for a in actions:
    # method may be 'module.method' or plain; GL call takes [sid, module, method]
    if "." in a:
        mod, func = a.split(".", 1)
    else:
        mod, func = "mesh", a
    r = call(func) if mod == "mesh" else G.rpc("call", [sid, mod, func, {}])
    has_err = "error" in r and r["error"]
    notfound = has_err and ("not found" in json.dumps(r["error"]).lower() or "32601" in json.dumps(r["error"]))
    res = r.get("result")
    if not notfound:
        print("LIVE  %-28s -> %s" % (a, json.dumps(res)[:160] if res is not None else ("ERR " + json.dumps(r["error"])[:120] if has_err else "(null)")))

