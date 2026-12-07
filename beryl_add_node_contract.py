"""Find what 'info' cntr_add_node needs + seed whatever store backs it.
 [1] add_nodes param contract: node_mngt / node_mngt_frontend / mesh-utils string pools
 [2] preconfig store paths: gl-mesh binary open-strings + /tmp/.uci/gl-mesh + boot log lines
 [3] lfactory store: baseline get_encrypted_macs, set_factory_mac (both beacons), direct set test
 [4] add_nodes alt param shapes (infolist / nodes / info-map) - fast errors vs timeouts
 [5] if store writable: re-assert new_join_confirmed, restart gl-mesh, frames+scan+add_nodes verdict
"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] add_nodes param contract (node_mngt pools) ==")
print(bsh("for f in node_mngt node_mngt_frontend; do echo \"--- $f ---\"; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/$f.lua | grep -aiE 'add_node|infolist|maclist|info|node|preconfig' | sort -u | head -30; done; "
          "echo '--- mesh-utils add_node context ---'; strings /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua | grep -aiE 'add_node|info|preconfig|cntr_' | sort -u | head -20", t=60))

print("== [2] preconfig store paths + UCI runtime state + boot lines ==")
print(bsh("strings /usr/sbin/gl-mesh | grep -aE '^/etc|^/tmp|^/data|\\.odl|preconfig|files/|node_db|\\.json' | sort -u | head -25; "
          "echo '--- /tmp/.uci/gl-mesh ---'; cat /tmp/.uci/gl-mesh 2>/dev/null | head -30; "
          "echo '--- gl-mesh boot: preconfig/whitelist lines ---'; grep -aiE 'preconfig|whitelist|white_list|black_white|mesh_node' /var/log/gl-mesh | tail -10", t=60))

print("== [3] lfactory encrypted_macs store ==")
LFT = r"""
local lf = require 'lfactory'
local mpre = require 'gl.mesh_preconfig'
local g = lf.get_encrypted_macs()
print('baseline get_encrypted_macs type=' .. type(g), g and #g or 0)
local ok1, r1 = pcall(mpre.set_factory_mac, 'MAC_17')
print('set_factory_mac(193) ->', tostring(r1))
local ok2, r2 = pcall(mpre.set_factory_mac, 'MAC_24')
print('set_factory_mac(195) ->', tostring(r2))
local g2 = lf.get_encrypted_macs()
print('after get_encrypted_macs type=' .. type(g2), g2 and #g2 or 0, g2 and table.concat(g2, ' ') or '')
local ok3, r3 = pcall(lf.set_encrypted_macs, {'MAC_17','MAC_24'})
print('direct lf.set_encrypted_macs ok=' .. tostring(ok3) .. ' r=' .. tostring(r3))
print('mpre.get_factory_macs ->', json_encode(mpre.get_factory_macs()))
print('LFT_DONE')
"""
LFT = LFT.replace("json_encode(", "tostring(")
rc, out, err = b.run("cat > /tmp/_lft.lua <<'LTFEOF'\n%s\nLTFEOF\n/usr/bin/eco /tmp/_lft.lua 2>&1 | head -20; rm -f /tmp/_lft.lua" % LFT, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:200])

print("== [4] add_nodes param shapes ==")
def rpc_call(m, p=None, t=25):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
shapes = {
 "plain": {"maclist":["MAC_17","MAC_24"]},
 "infolist": {"maclist":["MAC_17","MAC_24"],
              "infolist":[{"model":"Beacon 2","name":"193","manufacturer":"Nokia","factory_mac":"MAC_17"},
                          {"model":"Beacon 2","name":"195","manufacturer":"Nokia","factory_mac":"MAC_24"}]},
 "nodes": {"nodes":[{"mac":"MAC_17","model":"Beacon 2","name":"193"},
                   {"mac":"MAC_24","model":"Beacon 2","name":"195"}]},
 "infomap": {"maclist":["MAC_17","MAC_24"],
             "info":{"MAC_17":{"model":"Beacon 2","name":"193"},
                     "MAC_24":{"model":"Beacon 2","name":"195"}}},
 "single": {"mac":"MAC_17"},
}
for name, shape in shapes.items():
    t0 = time.time()
    try:
        r = rpc_call("add_nodes", shape, t=15)
        print("  %-8s -> %s (%.1fs)" % (name, json.dumps(r)[:160], time.time()-t0))
    except Exception as e:
        print("  %-8s EXC %s (%.1fs)" % (name, str(e)[:80], time.time()-t0))
bsh("sleep 2; grep -aE 'cntr_add_node|add nodes' /var/log/gl-mesh | tail -3", t=40)
b.close()
print("PHASE-1 DONE (store seed results above decide the restart step)")


