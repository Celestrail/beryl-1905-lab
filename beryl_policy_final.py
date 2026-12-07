"""[1] re-test onbd_controller.onb_* RPC verbs (app-side policy channel; memory says onb_set/onb_status existed);
 [2] find gl.mesh.uds / onboarding-policy push path (how the app writes preconfig = the legit whitelist);
 [3] official MT3000 firmware from the CDN index."""
import os, sys, json, hashlib, re, urllib.request
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=45):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] onbd_controller.onb_* RPC verbs ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(mod,meth,p=None):
    try:
        r = G.rpc("call",[sid,mod,meth]+([p] if p is not None else []))
        return r.get("result", r.get("error"))
    except Exception as e:
        return {"_exc": str(e)[:60]}
for meth in ("onb_status","onb_set","onb_trigger","get_policy","set_policy","onboarding_policy",
             "sync_onboarding_policy","apply_onboarding_policy","preconfig_apply","get_onb_policy"):
    print("  onbd_controller.%s ->" % meth, json.dumps(call("onbd_controller", meth))[:140])
print("  mesh.get_preconfig ->", json.dumps(call("mesh","get_preconfig"))[:120])
print("  mesh.set_preconfig {factory_macs} ->", json.dumps(call("mesh","set_preconfig",{"factory_macs":["MAC_17","MAC_24"]}))[:140])

print("== [2] how the app pushes the onboarding policy (GL cloud/UDS channel) ==")
print(bsh("echo '--- gl.mesh.uds module: what it reads/writes ---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/uds.lua 2>/dev/null | grep -aiE 'onboard|policy|preconfig|factory|http|/api|uds' | head -15; "
          "echo '--- gl-cloud onboarding endpoints ---'; "
          "strings /usr/bin/gl-cloud 2>/dev/null | grep -aiE 'onboarding|preconfig|mesh_node|factory_mac' | head -10; "
          "echo '--- gl-tertf/01-gl-mesh hotplug: policy hook? ---'; cat /etc/hotplug.d/gl-tertf/01-gl-mesh 2>/dev/null | head -20; "
          "echo '--- /etc/hotplug.d/gl-tertf dir ---'; ls /etc/hotplug.d/gl-tertf/ 2>/dev/null", t=50))

b.close()

print("== [3] official MT3000 firmware (CDN) ==")
try:
    html = urllib.request.urlopen("https://dl.gl-inet.com/firmware/", timeout=30).read().decode(errors="replace")
    urls = re.findall(r'https?://[^\s"\'<>]+?mt3000[^\s"\'<>]*', html, re.I)
    print("mt3000 URLs in firmware index:", urls[:6] if urls else "(none inline; SPA - need API)")
    for api in ("https://dl.gl-inet.com/firmware/mt3000.json",
                "https://dl.gl-inet.com/api/firmware?model=MT3000",
                "https://www.gl-inet.com/api/firmware/mt3000.json"):
        try:
            d = urllib.request.urlopen(api, timeout=20).read().decode(errors="replace")
            print("API OK:", api, "->", d[:300]); break
        except Exception as e:
            print("API miss:", api, str(e)[:60])
except Exception as e:
    print("cdn err:", str(e)[:120])
print("DONE")


