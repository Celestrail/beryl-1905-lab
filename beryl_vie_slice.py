"""Find the exact slice of build_vie output that parse_agent_scan_vie accepts.
The controller: gl_ie = gl_ie.decode(raw); if gl_ie:byte(k)==OUI_TYPE_AGENT_SCAN then parse_agent_scan_vie(gl_ie).
So parse wants the GL_IE content (OUI+type+attrs), i.e. build_vie output minus the leading 'dd'+len wrapper.
Test slices + also gl_ie.decode to mirror the controller path exactly."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r=pcall(require,m) return o and r or nil end
local onbd = req('gl.mesh.onbd'); local utils = req('gl.mesh.utils'); local crypt = req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local OUI = utils.get_gl_mesh_oui()
local DFM, DP, DM = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

local MAC='MAC_17'
local fk, pk = macb(MAC), crypt.gen_x25519_key()
local attrs = string.char(DFM)..fk..string.char(DP)..pk..string.char(DM)..'Beacon 2'
local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
print('vie full = '..hexb(vie))
print('vie[1]='..hexb(vie:sub(1,1))..' vie[2]='..hexb(vie:sub(2,2))..' vie[3]='..hexb(vie:sub(3,3)))

local function tryparse(lbl, v)
  local o2, r = pcall(onbd.parse_agent_scan_vie, v)
  local d
  if o2 and type(r)=='table' then
    local ks={} for k in pairs(r) do ks[#ks+1]=k end
    d='OK keys={'..table.concat(ks,',')..'} fmac='..tostring(r.factory_mac)..' pklen='..tostring(type(r.pubkey)=='string' and #r.pubkey)
  elseif o2 then d='non-table: '..tostring(r):sub(1,30)
  else d='ERR '..tostring(r):sub(1,50) end
  print(string.format('parse(%s len=%d) -> %s', lbl, #v, d))
  return o2 and type(r)=='table' and r
end

-- candidate slices
tryparse('full', vie)
tryparse('drop1(dd)', vie:sub(2))
tryparse('drop2(dd+len)', vie:sub(3))      -- OUI+type+attrs  <-- controller's gl_ie content
tryparse('drop2+OUI', vie:sub(6))          -- type+attrs
tryparse('type+attrs', string.char(onbd.OUI_TYPE_AGENT_SCAN)..attrs)
tryparse('attrs-only', attrs)

-- mirror controller exactly: gl_ie.decode if it exists
local gl_ie = req('gl.mesh.gl-ie') or req('gl.mesh.ie')
print('gl_ie module: '..tostring(gl_ie~=nil))
if gl_ie then
  local o3, d = pcall(gl_ie.decode, vie)
  print('gl_ie.decode(vie) -> '..(o3 and ('type='..type(d)) or ('ERR '..tostring(d):sub(1,60))))
  if o3 then tryparse('decoded', d) end
end
print('SLICE_DONE')
"""
rc, out, err = b.run("cat > /tmp/_sl.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_sl.lua 2>&1; rm -f /tmp/_sl.lua" % LUA, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err[:300])
b.close()
print("DONE")

