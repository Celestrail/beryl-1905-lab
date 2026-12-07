import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=90):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require,m) return o and r or nil end
local mu = req('gl.mesh.mesh-utils')
local f = mu.add_node_white_list_runtime_mac
local tries = {
  'MAC_17',
  'MAC_19',
  'ac8fa9fa8261',
  'MAC_16',
}
for i, v in ipairs(tries) do
  local ok, r = pcall(f, v)
  print(string.format('try%d %s -> %s', i, v, ok and tostring(r) or ('ERR '..tostring(r):sub(1,50))))
end
-- table forms
local tbls = {
  {mac='MAC_17'},
  {mac='MAC_17', factory_mac='MAC_17'},
  {factory_mac='MAC_17'},
  {{mac='MAC_17'}},
}
for i, t in ipairs(tbls) do
  local ok, r = pcall(f, t)
  print(string.format('tbl%d -> %s', i, ok and tostring(r) or ('ERR '..tostring(r):sub(1,50))))
end
-- maybe it's sync_mesh_node_list / build_mesh_node_list driven from uci:
for _, n in ipairs({'sync_mesh_node_list','build_mesh_node_list','clear_mesh_node_list','apply_acl_list'}) do
  print(n..' type='..type(mu[n]))
end
-- what does build_mesh_node_list return? (the source list)
local ok, bl = pcall(mu.build_mesh_node_list)
if ok then
  local ks = {}
  if type(bl)=='table' then for k,v in pairs(bl) do ks[#ks+1]=k..'='..tostring(v):sub(1,30) end end
  print('build_mesh_node_list -> ' .. tostring(bl) .. (type(bl)=='table' and (' {'..table.concat(ks,',')..'}') or ''))
end
print('WL_TRIES_DONE')
"""
out = bsh("cat > /tmp/_wt.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_wt.lua 2>&1; rm -f /tmp/_wt.lua" % LUA)
print(out if out.strip() else "(empty)")

print("== mesh_node after tries ==")
print(bsh("cat /proc/gl-black_white_list/mesh_node"))
print("== uci: where mesh_node list persists (gl-mesh node entries) ==")
print(bsh("uci show gl-mesh | grep -aiE 'node|mac|white' | head -10; echo '--- /etc/config/gl-mesh ---'; cat /etc/config/gl-mesh"))
b.close()
print("DONE")


