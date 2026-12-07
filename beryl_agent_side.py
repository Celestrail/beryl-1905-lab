"""Read-only: learn the JOINER-side auth construction from onbd_agent.lua,
grab controller pubkey+salt, and confirm onbd_code. No frame firing."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] onbd_agent.lua: proof + auth VIE construction ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd_agent.lua 2>/dev/null | grep -aiE 'calc_proof|agen_auth|x25519|shared_key|pubkey|salt|code|proof|hmac|sha256|onbd_code|build_vie|OUI_TYPE|DATA_TYPE|cmdu|cmdu|search|response' | sort -u | head -60"))

print("\n== [2] agent function list ==")
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local ok, ag = pcall(require, 'gl.mesh.onbd_agent')
print('require onbd_agent=' .. tostring(ok))
if ok then
  for k,v in pairs(ag) do
    if type(v)=='function' then print('  fn  ' .. k) end
  end
end
-- what does calc_proof actually take? read onbd module source region via strings of onbd.lua
"""
print(bsh("cat > /tmp/_ag.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ag.lua 2>&1; rm -f /tmp/_ag.lua" % LUA, t=40))

print("\n== [3] controller broadcast: pubkey + salt (read cntr VIEs) ==")
LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local utils = require 'gl.mesh.utils'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
-- cntr_vies holds the controller's own broadcast VIEs (pubkey + salt). Read them.
local okv, vies = pcall(function() return onbd.cntr_get_vies and onbd.cntr_get_vies() end)
print('cntr_get_vies -> ' .. tostring(okv))
if not okv or type(vies)~='table' then
  -- fallback: build a fresh CNTR_PUBKEY vie from a known keygen so we see layout only
  print('(no cntr_get_vies; will derive from live broadcast frame instead)')
end
if type(vies)=='table' then
  for i,v in ipairs(vies) do
    print('  vie['..i..'] len=' .. (type(v)=='string' and #v or 'NA') .. ' head=' .. hexb(v):sub(1,64))
  end
end
"""
print(bsh("cat > /tmp/_cnv.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_cnv.lua 2>&1; rm -f /tmp/_cnv.lua" % LUA2, t=40))

print("\n== [4] onbd_code stability (two reads 3s apart) ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE 'onbd_code|code|remain' -A1 | head -6; sleep 3; ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))

b.close()
print("\nDONE")
