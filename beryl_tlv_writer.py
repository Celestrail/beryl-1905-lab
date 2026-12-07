"""[1] Call the real whitelist writer (mesh-utils.add_node_white_list_runtime_mac) under eco for both beacons;
[2] build the gl_ie tlv object with gl.mesh.tlv and feed parse_agent_scan_vie the OBJECT (test tlv.from on each
candidate content slice); [3] check the 20:40 scan verdict in the active gl-mesh log."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=90):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [0] active gl-mesh log: 20:xx scan verdicts ==")
print(bsh("grep -aE 'onboarding scan' /var/log/gl-mesh 2>/dev/null | tail -6"))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require,m) return o and r or nil end
local onbd = req('gl.mesh.onbd'); local crypt = req('gl.mesh.crypt'); local utils = req('gl.mesh.utils')
local mu = req('gl.mesh.mesh-utils')
local tlv = req('gl.mesh.tlv')
print('mu='..tostring(mu~=nil)..' tlv='..tostring(tlv~=nil))

if mu then
  local ks = {} for k,v in pairs(mu) do ks[#ks+1]=k..'='..type(v) end
  print('mu keys: '..table.concat(ks, ' '):sub(1,400))
  local f = mu.add_node_white_list_runtime_mac
  print('add_node_white_list_runtime_mac type='..type(f))
  if f then
    for _, mac in ipairs({'MAC_17','MAC_24'}) do
      local o1, r1 = pcall(f, mac)
      print('add(mac) -> '..(o1 and tostring(r1) or ('ERR '..tostring(r1):sub(1,60))))
      -- maybe signature is (mac, factory_mac)
      if not o1 then
        local o2, r2 = pcall(f, mac, mac)
        print('add(mac,mac) -> '..(o2 and tostring(r2) or ('ERR '..tostring(r2):sub(1,60))))
      end
    end
  end
end

-- tlv module round-trip: which content slice does tlv.from accept, and does parse like the object?
local DFM, DP, DM = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end
local fk, pk = macb('MAC_17'), crypt.gen_x25519_key()
local attrs = string.char(DFM)..fk..string.char(DP)..pk..string.char(DM)..'Beacon 2'
local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
if not ok then print('build_vie fail'); os.exit(0) end
local OUI = utils.get_gl_mesh_oui()
local content = OUI .. string.pack('>I4', #vie) .. vie   -- wire vendor-TLV value
local sly = {'vie-full', vie, 'vie-no-dd', vie:sub(2), 'vie-body', vie:sub(3), 'OUI+I4+vietrail', OUI..string.pack('>I4', #vie:sub(3))..vie:sub(3)}
for i=1,#sly,2 do
  local lbl, raw = sly[i], sly[i+1]
  local o1, obj = pcall(tlv.from, raw)
  if o1 and obj ~= nil then
    local o2, res = pcall(onbd.parse_agent_scan_vie, obj)
    local d
    if o2 and type(res)=='table' then
      local ks2={} for k in pairs(res) do ks2[#ks+1]=k end
      d='** PARSE OK keys={'..table.concat(ks2,',')..'} fmac='..tostring(res.factory_mac)
    elseif o2 then d='non-table: '..tostring(res):sub(1,30)
    else d='parse ERR '..tostring(res):sub(1,50) end
    print(string.format('tlv.from(%s) ok -> parse %s', lbl, d))
  else
    print(string.format('tlv.from(%s) ERR %s', lbl, tostring(obj):sub(1,50)))
  end
end
-- tlv.new variant
local o3, obj2 = pcall(tlv.new, content)
if o3 then
  local o4, res2 = pcall(onbd.parse_agent_scan_vie, obj2)
  print('tlv.new(content) -> parse: '..(o4 and (type(res2)=='table' and ('** TABLE fmac='..tostring(res2.factory_mac)) or 'nil') or ('ERR '..tostring(res2):sub(1,50))))
end
print('TLV_DONE')
"""
out = bsh("cat > /tmp/_tu.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_tu.lua 2>&1; rm -f /tmp/_tu.lua" % LUA)
print("==== eco run ====")
print(out if out.strip() else "(empty)")

print("== [2b] mesh_node view after writer calls ==")
print(bsh("cat /proc/gl-black_white_list/mesh_node"))
b.close()
print("DONE")

