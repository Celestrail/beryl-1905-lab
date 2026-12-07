"""[1] ubus gl-mesh get_info (the preconfig store surface: allowed_factory_macs / preconfig_state / nodes)
[2] onbd_controller + onbd_agent strings: the preconfig backing store path (uci/tmp/file)
[3] set_onboard_code param shapes (the GL app 'pair by code' writer)
[4] /tmp gl-mesh node/preconfig data files
Then: write beacons into whatever the store is, restart, re-trigger + verdict."""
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

print("== [1] ubus gl-mesh get_info (preconfig store surface) ==")
print(bsh("ubus call gl-mesh get_info 2>&1 | head -40; "
          "echo '--- gl-mesh ubus method list ---'; ubus list gl-mesh 2>/dev/null; "
          "echo '--- try each onbd-ish ubus method ---'; "
          "for m in get_info get_preconfig get_onbd_code refresh_onbd_code set_onboard_code add_nodes remove_nodes; do "
          "echo \"-- $m --\"; ubus call gl-mesh $m 2>&1 | head -4; done", t=60))

print("== [2] preconfig backing-store path (strings in onbd modules) ==")
print(bsh("for f in onbd_controller onbd_agent onbd; do "
          "echo \"--- $f ---\"; strings /usr/local/lib/lua/5.4/gl/mesh/$f.lua 2>/dev/null "
          "| grep -aiE '^/|/tmp|/etc|uci|preconfig_|node_|precfg_|_file|_path|_store|json|odl' | sort -u | head -15; done", t=40))

print("== [3] set_onboard_code param shapes ==")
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
        return {"_exc":str(e)[:60]}
for shape in ({"code":"1234"}, {"code":1234}, {"onbd_code":"1234"},
              {"code":"1234","remain":300}, {"maclist":["MAC_17"]},
              {"factory_macs":["MAC_17","MAC_24"]},
              {"enabled":True}, {}):
    print("  set_onboard_code %s ->" % json.dumps(shape), json.dumps(call("set_onboard_code", shape))[:120])
print("  add_nodes {maclist+info} ->", json.dumps(call("add_nodes",
      {"maclist":["MAC_17","MAC_24"],
       "info":{"model":"Beacon 2","name":"nokia","factory_mac":"MAC_17"}}))[:140])

print("== [4] /tmp gl-mesh data files ==")
print(bsh("ls -la /tmp/ | grep -aiE 'mesh|preconfig|gcom|wps|onbd' ; "
          "find /tmp -maxdepth 1 -name '*gl*' 2>/dev/null; cat /tmp/_meshls.txt 2>/dev/null | head -20", t=30))

b.close()
print("DONE")


