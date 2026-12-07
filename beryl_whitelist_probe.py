"""Probe Beryl for a manual MAC/serial whitelist or adopt writer:
(A) uci show gl-mesh/mesh/onbd for whitelist/adopt fields,
(B) RPC candidate methods (mesh.*, onbd_controller.*, wps.*) - which exist,
(C) if an adopt/whitelist writer exists, add 193 + 195 MACs and watch topology type flip."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

MACS = {"193": "MAC_17", "195": "MAC_24"}

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== uci gl-mesh / prplmesh / onbd =='; "
    "uci show gl-mesh 2>/dev/null; echo ---; uci show prplmesh 2>/dev/null; "
    "echo '== whitelist/adopt/wps in uci =='; "
    "uci show 2>/dev/null | grep -aiE 'whitelist|adopt|wps|onb_' | head -30; "
    "echo '== gl-mesh init: options it accepts =='; "
    "grep -aiE 'whitelist|adopt|wps' /etc/init.d/gl-mesh 2>/dev/null | head -10; "
    "grep -l whitelist /usr/lib/lua/luacore/*.lua /usr/lib/lua/luci-app/*.lua 2>/dev/null | head",
    timeout=30)
print(out)

# (B) probe RPC candidates
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt("__GLPW__", ch["salt"])
sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
    ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]

def q(mod, meth, params=None):
    r = G.rpc("call", [sid, mod, meth] + ([params] if params is not None else []))
    return r.get("result", r.get("error"))

candidates = [
    ("mesh", "get_wps_status", {}),
    ("mesh", "add_wps", None),
    ("mesh", "wps_add", None),
    ("mesh", "whitelist_add", None),
    ("mesh", "add_node", None),
    ("mesh", "adopt_node", None),
    ("mesh", "set_node", None),
    ("mesh", "get_status", {}),
    ("onbd_controller", "onb_status", {}),
    ("onbd_controller", "onb_trigger", {}),
    ("onbd_controller", "onb_set", None),
    ("wps", "get_status", None),
    ("wps", "add", None),
]
print("== RPC method probe ==")
for mod, meth, p in candidates:
    try:
        r = q(mod, meth, p)
        s = json.dumps(r) if r is not None else "None"
        tag = "EXISTS " if ("not found" not in s.lower() and "invalid" not in s.lower()) else ""
        print("%-30s -> %s %s" % (mod + "." + meth, tag, s[:130]))
    except Exception as e:
        print("%-30s ERR %s" % (mod + "." + meth, str(e)[:80]))

b.close()
print("\nDONE")


