"""Read-only: introspect gl.mesh.onbd on Beryl (function set + calc_proof signature)
and extract the controller's CNTR_PUBKEY VIE (pubkey/salt) from the live broadcast."""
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

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
print('== onbd fields ==')
for k,v in pairs(onbd) do print('  ' .. k .. ' = ' .. type(v)) end

-- probe signatures via deliberate bad-arg errors
local function probe(fn, name, ...)
  local o, r = pcall(function() return fn(...) end)
  print(name .. ' probe -> ' .. tostring(o) .. ' | ' .. tostring(r):sub(1,90))
end
if onbd.calc_proof then
  probe(onbd.calc_proof, 'calc_proof()', )
  probe(onbd.calc_proof, 'calc_proof("x")', 'x')
  probe(onbd.calc_proof, 'calc_proof("k","m")', 'k', 'm')
  probe(onbd.calc_proof, 'calc_proof("k","m","c")', 'k', 'm', 'c')
end
if onbd.build_vie then
  probe(onbd.build_vie, 'build_vie()')
end
if onbd.build_pubkey_vie_hex then
  probe(onbd.build_pubkey_vie_hex, 'build_pubkey_vie_hex()', )
  probe(onbd.build_pubkey_vie_hex, 'build_pubkey_vie_hex("aa")', 'aa')
  probe(onbd.build_pubkey_vie_hex, 'build_pubkey_vie_hex("aa","bb")', 'aa', 'bb')
end
if onbd.parse_agent_scan_vie then
  print('parse_agent_scan_vie exists')
end
print('OUI_TYPE_AGEN_AUTH=' .. tostring(onbd.OUI_TYPE_AGEN_AUTH))
print('DATA_TYPE_PROOF=' .. tostring(onbd.DATA_TYPE_PROOF) .. ' CIPHER_TEXT=' .. tostring(onbd.DATA_TYPE_CIPHER_TEXT) .. ' SALT=' .. tostring(onbd.DATA_TYPE_SALT))
"""
print("== [1] introspect gl.mesh.onbd ==")
print(bsh("cat > /tmp/_onbd.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_onbd.lua 2>&1; rm -f /tmp/_onbd.lua" % LUA, t=60))

LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local i1905 = require 'gl.mesh.i1905'
local onbd = require 'gl.mesh.onbd'
local utils = require 'gl.mesh.utils'
local hexb = function(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
-- read Beryl's own saved broadcast frame (built earlier via same module) and parse its VIEs
local f = io.open('/tmp/_fr_195.hex','r')
local hexdata = f and f:read('*a') or ''
f:close()
if hexdata == '' then print('no /tmp/_fr_195.hex (template from earlier build gone after reboot?)'); return end
-- decode hex
local b = (hexdata:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end))
print('frame len=' .. #b)
local okp, c = pcall(i1905.cmdu_from, b)
if not okp or type(c)~='table' then print('cmdu_from failed: ' .. tostring(c)); return end
for tlv in c:tlvs() do
  if tlv:type() == i1905.TLV_TYPE_VENDOR_SPECIFIC then
    local body = tlv:data()
    local okv, parsed = pcall(onbd.decode_vie, body)
    if okv and parsed then
      print('VIE OUI_TYPE=' .. tostring(parsed.oui_type or parsed.type) .. ' attrs: ' .. (hexb(body):sub(1,120)))
    end
  end
end
-- also check the live cntr pubkey via module API
local okc, pub = pcall(function() return onbd.cntr_get_pubkey() end)
print('cntr_get_pubkey -> ' .. tostring(okc) .. ' ' .. (okc and hexb(pub) or tostring(pub)))
"""
print("\n== [2] controller pubkey + broadcast VIE parse ==")
print(bsh("cat > /tmp/_cntr.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_cntr.lua 2>&1; rm -f /tmp/_cntr.lua" % LUA2, t=60))

b.close()
print("\nDONE")
