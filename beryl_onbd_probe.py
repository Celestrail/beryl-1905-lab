import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

LUA = r"""package.path='/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;'..package.path
package.cpath='/usr/local/lib/lua/5.4/?.so;/usr/lib/lua/?.so;'..package.cpath
local ok, res = pcall(function()
  local onbd = require 'gl.mesh.onbd'
  io.write('ONBD_KEYS: ')
  local ks={}
  for k,_ in pairs(onbd) do ks[#ks+1]=k end
  table.sort(ks)
  io.write(table.concat(ks,' '))
  io.write('\n')
  for _,n in ipairs({'OUI_TYPE_NONE','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_CNTR_BH','OUI_TYPE_AGEN_AUTH','OUI_TYPE_AGENT_SCAN',
                    'DATA_TYPE_PUBKEY','DATA_TYPE_MAC','DATA_TYPE_FACTORY_MAC','DATA_TYPE_MODEL','DATA_TYPE_NAME','DATA_TYPE_HOSTNAME','DATA_TYPE_SALT'}) do
    io.write(n..' = '..tostring(onbd[n])..'\n')
  end
  -- GL OUI
  local okv, vu = pcall(require, 'gl.mesh.utils-vendor')
  if okv and vu then
    io.write('GL_MESH_OUI = '..tostring(vu.GL_MESH_OUI)..'\n')
    io.write('GL_MESH_OUI_BIN = '..tostring(vu.GL_MESH_OUI_BIN)..'\n')
  end
  local okc, uc = pcall(require, 'gl.mesh.utils')
  if okc and uc then
    io.write('UTILS get_gl_mesh_oui = '..tostring(uc.get_gl_mesh_oui and uc.get_gl_mesh_oui()))
  end
end)
if not ok then io.write('PCALL_ERR: '..tostring(res)..'\n') end
"""
def heredoc(lua, remote):
    return "cat > %s <<'AGNEOF'\n%s\nAGNEOF\nlua %s 2>&1; rm -f %s" % (remote, lua, remote, remote)

rc, out, err = b.run(heredoc(LUA, "/tmp/_onbd_probe.lua"), timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err[:300])
b.close()
print("DONE")
