"""Is the EasyMesh agent (i1905d / wld / gl-mesh) actually running on Beryl, and why does scan fail?
+ fresh-RPC confirm mesh.get_wps_status still returns data (rules out stale sid)."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== procs =='; "
    "pgrep -a i1905d; pgrep -a wld; pgrep -a gl-mesh; "
    "echo '== /proc check =='; ls /proc/$(pidof i1905d)/comm 2>/dev/null && cat /proc/$(pidof i1905d)/comm 2>/dev/null; "
    "echo '== gl-mesh init status =='; /etc/init.d/gl-mesh status 2>&1 | head; "
    "echo '== i1905d log tail (why scan fails) =='; tail -n 25 /var/log/i1905d.log 2>/dev/null; "
    "echo '== gl-mesh log tail =='; tail -n 15 /var/log/gl-mesh 2>/dev/null; "
    "echo '== i1905d startup log (fresh) =='; /var/log/i1905d*.log 2>/dev/null; logread -e 5s 2>/dev/null | grep -aiE 'i1905|mesh|onb' | tail -10",
    timeout=40)
print(out)
b.close()

# fresh RPC, confirm mesh.get_wps_status still live (not stale sid)
print("=== fresh RPC: mesh.get_wps_status ===")
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt("__GLPW__", ch["salt"])
sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
    ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def q(mod, meth, p=None):
    r = G.rpc("call", [sid, mod, meth] + ([p] if p is not None else []))
    return r.get("result", r.get("error"))
w = q("mesh", "get_wps_status")
print("get_wps_status:", json.dumps(w)[:300] if w is not None else None)
st = q("mesh", "get_status")
print("get_status status:", json.dumps(st.get("status"))[:300] if isinstance(st, dict) else st)
print("\nDONE")

