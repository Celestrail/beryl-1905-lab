"""ARM BERYL HUNT - v4 (heredoc seed, no SFTP):
1. write /tmp/_seed.lua via `cat <<'EOF'` heredoc, run it: seeds factory-mac whitelist (193/195/PC)
2. read store back via raw lfactory
3. assert gl-mesh flags + commit
4. restart i1905d + gl-mesh
5. verify discovery TX on eth1+ra0+rax0+rax3, then LEAVE IT HUNTING"""
import os, sys, json, hashlib, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

MACS = ["MAC_19", "MAC_11", "MAC_14"]

lua_seed = """package.path='/usr/lib/lua/?.lua;'..package.path
package.cpath='/usr/lib/lua/?.so;'..package.cpath
local ok, msg = pcall(function()
  local p = require'gl.mesh_preconfig'
  local list = {'MAC_19','MAC_11','MAC_14'}
  for i,m in ipairs(list) do print('seed', m, '->', tostring(p.set_factory_mac(m))) end
  local g = p.get_factory_macs().macs
  print('STORED_COUNT', #g)
  for i,m in ipairs(g) do print('STORED', m) end
end)
if not ok then print('LUA_ERR', msg) end
"""

lua_read = """package.path='/usr/lib/lua/?.lua;'..package.path
package.cpath='/usr/lib/lua/?.so;'..package.cpath
local lf = require'lfactory'
local m = lf.get_encrypted_macs() or {}
print('RAW_STORE_COUNT', #m)
for i,x in ipairs(m) do print('RAW', x) end
"""

def heredoc_cmd(lua_text, remote):
    return "cat > %s <<'AGNEOF'\n%s\nAGNEOF\nlua %s 2>&1; rm -f %s" % (remote, lua_text, remote, remote)

b = BerylSSH()
def run(name, cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:300])
    print()

run("[1] seed factory_macs (whitelist)", heredoc_cmd(lua_seed, "/tmp/_seed.lua"))
run("[2] read store back (raw lfactory)", heredoc_cmd(lua_read, "/tmp/_read.lua"))
run("[3] assert gl-mesh flags", "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; uci set gl-mesh.@base[0].onboard=1; uci set gl-mesh.@base[0].new_join_confirmed=1; uci commit gl-mesh; uci show gl-mesh | grep -E \"onboard|new_join\"")
run("[4] restart i1905d + gl-mesh", "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; service i1905d restart 2>&1; sleep 2; service gl-mesh restart 2>&1; sleep 5; ps -w | grep -E 'i1905d|gl-mesh' | grep -v grep")
run("[4b] re-assert flags post-restart", "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; uci set gl-mesh.@base[0].new_join_confirmed=1; uci commit gl-mesh; uci get gl-mesh.@base[0].new_join_confirmed")

time.sleep(8)
run("[5] discovery TX per iface (last 20)", "grep -E 'TOPOLOGY_DISCOVERY|VENDOR_SPECIFIC' /var/log/i1905d.log | tail -20 | sed -E 's/.*ifname: //' | sort | uniq -c")
run("[5b] i1905d log tail", "tail -5 /var/log/i1905d.log")

try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
    print("==== [6] mesh.get_status ====")
    print("onbd_scan_status:", st.get("onbd_scan_status"), "| node_add_status:", st.get("node_add_status"),
          "| onbd_code:", json.dumps(st.get("onbd_code")))
    ws = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
    print("wpslist:", json.dumps(ws.get("wpslist", []))[:400])
except Exception as e:
    print("RPC check err:", str(e)[:150])

b.close()
print("ARMED - Beryl whitelists 193/195/PC and hunts on eth1+ra0+rax0+rax3. Left running.")


