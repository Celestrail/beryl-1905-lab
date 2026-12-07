"""Find Beryl's enrolment-window OPEN command (GL RPC + ubus + ODL grep), verify state. Bounded."""
import os, sys, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gl_router as G
from beryl_ssh import BerylSSH  # noqa

G.login("root", os.environ.get("GLPW", "__GLPW__"))
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

def mcall(func, params=None):
    r = G.rpc("call", [sid, "mesh", func, params or {}])
    return r.get("result", {"_err": r.get("error")}) if "error" in r else r.get("result", r)

# A) window-open candidate method names (mesh module, GL RPC)
cands = ["start_wps", "open_wps", "set_wps", "trigger_wps", "wps_start", "wps_open",
         "start_enrollment", "open_enrollment", "enroll", "start_onbd", "onbd_open",
         "start_pairing", "pair", "open_pairing", "begin_wps", "wps_begin",
         "start_onboarding", "trigger_onboarding", "get_candidates", "get_scan_list",
         "get_agent_list", "get_node_list", "get_wps"]
print("== mesh module method scan ==")
live = []
for c in cands:
    r = mcall(c)
    is_err = isinstance(r, dict) and "_err" in r
    nf = is_err and ("not found" in json.dumps(r["_err"]).lower() or "32601" in json.dumps(r["_err"]))
    print("%-20s %s" % (c, ("LIVE -> " + json.dumps(r)[:140]) if not nf else "no"))
    if not nf:
        live.append(c)

# B) set_config with string-typed full shapes (UCI-native values are strings)
print("\n== mesh.set_config shapes ==")
for shape in [
    {"enabled": "1", "mode": "controller", "onboard": "1"},
    {"onboard": "1"},
    {"enabled": 1},
    {"mode": "controller", "enabled": 1},
]:
    r = mcall("set_config", shape)
    print(json.dumps(shape), "->", json.dumps(r)[:140])

# C) current status (baseline before opening)
st = mcall("get_status")
print("\n== status now ==", json.dumps(st)[:400])

# D) grep the ODL/Lua on Beryl for wps method names the wld/amx layer exposes
b = BerylSSH()
rc, out, _ = b.run(
    "grep -rhiE 'wps|enroll|onboard' /etc/amx/wld/*.odl 2>/dev/null | head -20; "
    "echo ---mesh-strings---; strings /usr/sbin/gl-mesh 2>/dev/null | grep -iE '^wps|_wps|wps_|enroll|onbd_' | sort -u | head -20; "
    "echo ---ubus-probe---; for m in start_wps open_wps wps begin_wps; do ubus call gl-mesh $m 2>&1 | head -1; done",
    timeout=30)
print("\n== Beryl-side grep/probe ==")
print(out)
b.close()

