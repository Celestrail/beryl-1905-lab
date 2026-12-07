"""Find which gate blocked the candidate + get the real whitelist writer signature.
[1] gl-mesh log: 'PRECONFIG-CANDIDATE authorized' vs 'invalid format' vs 'direct' vs 'blocked' (which one fired).
[2] introspect add_node_white_list_runtime_mac nparams/upvalues + the direct_candidate_allowed source (topology.lua:1370).
[3] try to add beacons to mesh_node correctly (procfs full-list write + the lua writer) and verify."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=90):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] which gate fired? ==")
print(bsh("grep -ahiE 'PRECONFIG-CANDIDATE|invalid format agent|direct_candidate|blocked|preconfig_online|agent scan vie|adding agent|candidat' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -20; "
          "echo '--- mesh_node / preconfig store on disk ---'; "
          "cat /etc/glinet/gl-mesh/* 2>/dev/null | head; ls /etc/glinet/gl-mesh 2>/dev/null; "
          "grep -rl 'ac:8f:a9\\|e0:1f:2b\\|ALCLB2A55934\\|ALCLB2B28282' /etc/glinet /tmp/.mesh* 2>/dev/null | head"))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require,m) return o and r or nil end
local mu = req('gl.mesh.mesh-utils')
print('== [2a] add_node_white_list_runtime_mac introspection ==')
local f = mu.add_node_white_list_runtime_mac
if f then
  local info = debug.getinfo(f, 'u')
  print('nparams='..tostring(info.nparams)..' nextra='..tostring(info.nextra)..' is_vararg='..tostring(info.is_vararg))
  local i=1
  while true do
    local n,v = debug.getupvalue(f, i)
    if not n then break end
    print(' up '..n..' = '..(type(v)~='userdata' and tostring(v):sub(1,30) or type(v)))
    i=i+1
  end
end
-- find direct_candidate_allowed logic (topology.lua:1370)
local top = req('gl.mesh.topology')
print('== [2b] topology module keys w/ white/candidat ==')
if top then for k,v in pairs(top) do if k:lower():match('white|candidat|direct|allow|node') then print('  '..k..'='..type(v)) end end end
"""
out = bsh("cat > /tmp/_gi.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_gi.lua 2>&1; rm -f /tmp/_gi.lua" % LUA)
print(out if out.strip() else "(empty)")

print("== [3] add beacons to mesh_node via procfs full-list rewrite ==")
out = bsh("echo '--- before ---'; cat /proc/gl-black_white_list/mesh_node; "
          "echo '--- write full list (existing + beacons) to mesh_node ---'; "
          "printf 'MAC_08\nMAC_09\nMAC_17\nMAC_24\n' > /proc/gl-black_white_list/mesh_node 2>&1; echo 'write rc='$?; "
          "echo '--- after ---'; cat /proc/gl-black_white_list/mesh_node; "
          "echo '--- sync via control ---'; echo 'sync' > /proc/gl-black_white_list/control 2>&1; echo 'sync rc='$?; sleep 1; "
          "echo '--- final ---'; cat /proc/gl-black_white_list/mesh_node")
print(out)

b.close()
print("DONE")

