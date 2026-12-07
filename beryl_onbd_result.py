"""Check onbd scan outcome after trigger_onbd_scan + spoofed SEARCHes; add_nodes client-timeout is
expected (it blocks until ONBD_ADD_TIMEOUT) - re-query the async results instead."""
import os, sys, json, hashlib, time
sys.path.insert(0, os.getcwd())
import gl_router as G
from beryl_ssh import BerylSSH

def rpc():
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def call(m, p=None):
        r = G.rpc("call",[sid,"mesh",m] + ([p] if p is not None else []))
        return r.get("result", r.get("error"))
    return call

call = rpc()
st = call("get_status", {})
if isinstance(st, dict) and "status" in st: st = st["status"]
print("== mesh.get_status ==")
for k in ("onbd_scan_status","node_add_status","onbd_code","wps"):
    print("  %s: %s" % (k, json.dumps(st.get(k))))

ws = call("get_wps_status", {})
print("== wpslist ==")
print(" ", json.dumps(ws.get("wpslist", []), indent=1)[:600] if isinstance(ws, dict) else json.dumps(ws)[:400])

try:
    nas = call("nodes_add_status", {})
    print("== nodes_add_status ==", json.dumps(nas)[:300])
except Exception as e:
    print("nodes_add_status ERR", str(e)[:80])

topo = call("get_topology", {})
print("== get_topology (nodes?) ==")
print(" ", json.dumps(topo)[:500])

b = BerylSSH()
def bsh(cmd, t=40):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"
print("\n== gl-mesh onboarding log (scan finished / adding / add nodes) ==")
print(bsh("grep -aE 'onboarding scan|adding agent|add nodes|node_add|trigger_onbd|agent scan|parse_agent' /var/log/gl-mesh /var/log/gl-mesh-wld 2>/dev/null | tail -20"))
print("\n== i1905d: RX/TX around the scan window (20:11-20:14) ==")
print(bsh("grep -ahE '2026/12/05 20:1[1-4]' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -aE 'RX|AP_AUTO|type: 0x000[789]' | tail -15"))
b.close()
print("DONE")

