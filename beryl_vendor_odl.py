"""Read the prplmesh ODL extension (the gl.mesh.utils-vendor object) + probe its RPC methods
as a manual adopt/whitelist writer on Beryl."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== extensions dir =='; ls /etc/amx/tr181-device/extensions/ 2>/dev/null; "
    "echo; echo '== prplmesh mapping ODL =='; cat /etc/amx/tr181-device/extensions/01_device-wifi_prplmesh_mapping.odl 2>/dev/null; "
    "echo; echo '== i1905d binary: utils-vendor / ODL param strings =='; "
    "strings /usr/sbin/i1905d | grep -iE 'utils-vendor|gl\\.mesh|onboard|Join|Whitelist' | head -30",
    timeout=40)
print(out)
b.close()

# probe candidate vendor RPC modules
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt("__GLPW__", ch["salt"])
sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
    ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]

def q(mod, meth, params=None):
    r = G.rpc("call", [sid, mod, meth] + ([params] if params is not None else []))
    return r.get("result", r.get("error"))

for mod in ("gl.mesh.utils-vendor", "gl.mesh", "utils-vendor", "vendor"):
    for meth in ("get_status", "get", "list", "get_onboarding", "add_joiner", "whitelist"):
        try:
            r = q(mod, meth)
            s = json.dumps(r) if r is not None else "None"
            if "not found" not in s.lower():
                print("%s.%s -> %s" % (mod, meth, s[:160]))
        except Exception as e:
            print("%s.%s ERR %s" % (mod, meth, str(e)[:60]))
# also re-list what modules the RPC layer exposes: try a bogus call that lists modules
try:
    print("bogus module probe:", json.dumps(q("zzz", "x"))[:120])
except Exception as e:
    print("probe err", str(e)[:80])
print("DONE")

