"""Read-only: get gl.mesh.onbd function list + calc_proof signature + GL OUI.
No frame firing, no writes. Small + bounded."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=50):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local utils = require 'gl.mesh.utils'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

print('== onbd functions/consts (non-nil, in pairs order) ==')
local n=0
for k,v in pairs(onbd) do
  if type(v)=='function' then
    n=n+1; print('  fn  ' .. k)
  end
end
print('function count=' .. n)

print('== key constants ==')
print('  OUI_TYPE_AGEN_AUTH  = ' .. tostring(onbd.OUI_TYPE_AGEN_AUTH))
print('  DATA_TYPE_PUBKEY    = ' .. tostring(onbd.DATA_TYPE_PUBKEY))
print('  DATA_TYPE_SALT      = ' .. tostring(onbd.DATA_TYPE_SALT))
print('  DATA_TYPE_PROOF     = ' .. tostring(onbd.DATA_TYPE_PROOF))
print('  DATA_TYPE_FACTORY_MAC=' .. tostring(onbd.DATA_TYPE_FACTORY_MAC))
print('  AGENT_AUTH_FAIL_MAX = ' .. tostring(onbd.AGENT_AUTH_FAIL_MAX))
local o = utils.get_gl_mesh_oui and utils.get_gl_mesh_oui() or nil
print('  GL_OUI = ' .. hexb(o))

print('== calc_proof signature probe (bad-arg -> error text) ==')
if onbd.calc_proof then
  local function tryit(label, ...)
    local args = {...}
    local o2, r2 = pcall(onbd.calc_proof, table.unpack(args))
    print('  ' .. label .. ' -> ok=' .. tostring(o2) .. ' | ' .. tostring(r2):sub(1,70))
  end
  tryit('()')
  tryit('(1arg)', 'aa')
  tryit('(2arg)', 'kkkk', 'mmmm')
  tryit('(3arg)', 'kkkk', 'mmmm', 'cccc')
  tryit('(4arg)', 'kkkk', 'ssss', 'cccc', 'mmmm')
else
  print('  calc_proof not exported on onbd (search other modules)')
end
"""
print(bsh("cat > /tmp/_oi.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_oi.lua 2>&1; rm -f /tmp/_oi.lua" % LUA, t=60))

b.close()
print("\nDONE")
