"""Read-only: exact UCI shape of gl-mesh node registry + gl-mesh.get_status preconfig/allowed_factory_macs,
   + gl-mesh ubus node methods, so the writer script uses the right verbs."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=45):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] gl-mesh UCI: is there a node list/section? (full) ==")
print(bsh("uci show gl-mesh 2>/dev/null; echo '--- raw file ---'; cat /etc/config/gl-mesh", t=25))

print("== [2] gl-mesh ubus node/preconfig methods ==")
print(bsh("for m in get_status get_preconfig preconfig add_node set_onboard_code refresh_onbd_code; do "
          "  echo \"-- gl-mesh.$m\"; ubus call gl-mesh $m '{}' 2>&1 | head -3; done", t=40))

print("== [3] mesh.get_status: preconfig_state + allowed_factory_macs + onbd fields ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None,timeout=None):
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
st = call("get_status", {})
st = st.get("status", st) if isinstance(st, dict) else {}
print(json.dumps(st, indent=1)[:1500])

print("== [4] gl-mesh ubus: any method that sets allowed_factory_macs / preconfig (the writer) ==")
print(bsh("echo '--- method names from the controller (strings in readable controller.lua region) ---'; "
          "grep -aoE '\"[a-z_]*(preconfig|factory_mac|node_add|allowed|set_node|add_node|precfg)[a-z_]*\"' "
          "/usr/local/lib/lua/5.4/gl/mesh/controller.lua 2>/dev/null | sort -u | head -30", t=30))
b.close()
print("DONE")

