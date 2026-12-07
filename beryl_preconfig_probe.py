"""Step 1 of the firmware-compare plan:
 [1] Beryl exact firmware version + model (for pulling the official image).
 [2] probe GL preconfig RPC surface (the 'pre-provisioned mesh nodes' writer that may feed
     the factory_mac gate directly - a far cheaper unblock than firmware surgery).
 [3] list the i1905d / gl-mesh / wld opkg package versions on the box (the blobs we'll
     compare against official + open)."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
import gl_router as G
from beryl_ssh import BerylSSH

print("== [1] Beryl model + firmware version ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None):
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
def syscall(m,p=None):
    r = G.rpc("call",[sid,"system",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
dev = syscall("get_device", {"username":"root"})
print(json.dumps(dev)[:800])

b = BerylSSH()
def bsh(cmd,t=45):
    rc,o,e = b.run(cmd, timeout=t)
    return o if o.strip() else "(empty)"
print("== [3] mesh/i1905d/wld package versions on box ==")
print(bsh("opkg list-installed 2>/dev/null | grep -aiE 'i1905|gl-mesh|prplmesh|wld|amx|preconfig' | head -15"))

print("== [2] preconfig RPC surface (GL pre-provisioned node writer) ==")
import urllib.request
for mod in ("mesh","preconfig","gl-mesh"):
    for meth in ("preconfig","preconfig_get","preconfig_set","get_preconfig","set_preconfig",
                 "save_dev","load_preconfig","preconfig_add_mac","add_preconfig_mac",
                 "set_preconfig_mac","preconfig_nodes"):
        body = json.dumps({"jsonrpc":"2.0","id":1,"method":"call",
                           "params":[sid,mod,meth]}).encode()
        req = urllib.request.Request("http://192.168.8.1/rpc", data=body,
                                     headers={"Content-Type":"application/json"})
        try:
            with G.opener.open(req, timeout=8) as resp:
                r = json.loads(resp.read().decode())
            res = r.get("result")
            if isinstance(res, dict) and res.get("message"):
                tag = "MISS"
            else:
                tag = "HIT "
            print("%s %s.%s -> %s" % (tag, mod, meth, json.dumps(res if res is not None else r.get("error"))[:120]))
        except Exception as e:
            print("    %s.%s ERR %s" % (mod, meth, str(e)[:50]))
b.close()
print("DONE")

