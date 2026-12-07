"""The last wall: what 'info' does cntr_add_node:331 index, and where does the onboarding code live?
 [1] uci show gl-mesh (full): node sections + any onbd_code / onboarding field now present
 [2] gl-mesh log: any onbd_code / onboarding-code value
 [3] field contract: cntr_add_node indexed fields + mesh-utils build_mesh_node_list
 [4] find the get-onbd-code RPC surface (mesh.* method list) + read the code back"""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] uci show gl-mesh ==")
print(bsh("uci show gl-mesh 2>/dev/null | grep -aviE 'ts_|ap_|wireless|dhcp|interface' | head -60", t=40))

print("== [2] onboarding-code value in gl-mesh log ==")
print(bsh("grep -ainE 'onbd_code|onboard.?code|pairing.?code|\\bcode\\b' /var/log/gl-mesh | grep -aviE 'gl-mesh\\[' | tail -12", t=40))

print("== [3] cntr_add_node indexed fields + build_mesh_node_list ==")
print(bsh("echo '--- onbd_controller const pool (field names) ---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua | grep -aiE 'factory_mac|model|node_name|manufacturer|serial|pubkey|privkey|onbd|info|pending|candidat|preconfig|allowed' | sort -u | head -40; "
          "echo '--- mesh-utils build_mesh_node_list context ---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua | grep -aiE 'build_mesh_node_list|add_node_white_list|mesh_node|gl-mesh|uci|node\\[' | sort -u | head -25", t=50))

print("== [4] mesh.* RPC surface + read code back ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None):
    try:
        r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
        return r.get("result", r.get("error"))
    except Exception as e:
        return {"_exc":str(e)[:70]}
for m in ("get_onbd_code","get_onboarding_code","get_onb_code","refresh_onbd_code",
          "get_onb_status","get_onbd_status","get_preconfig","get_pending_nodes"):
    r = call(m, {})
    print("  %-22s -> %s" % (m, json.dumps(r)[:140]))
# also onbd_controller onb_status
r = call("get_status", {})
print("get_status keys:", json.dumps(list(r.keys()))[:200] if isinstance(r,dict) else r)
print("node_add_status:", r.get("node_add_status"), "| onbd_scan_status:", r.get("onbd_scan_status"), "| onbd_code field:", r.get("onbd_code"))
b.close()
print("DONE")

