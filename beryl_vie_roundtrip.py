"""Round-trip: build_vie output -> parse_agent_scan_vie. Reveals the true VIE layout (raw vs hex string,
OUI prefix or not, type byte position). Then prints the exact winning VIE bytes for both beacons."""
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
local function unhex(h) local t={} for i=1,#h,2 do t[#t+1]=string.char(tonumber(h:sub(i,i+1),16)) end return table.concat(t) end
local OUI = utils.get_gl_mesh_oui()
local DFM, DP, DM, DN, DH = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL, onbd.DATA_TYPE_NAME, onbd.DATA_TYPE_HOSTNAME
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

local MAC = 'MAC_17'
local fk, pk, model = macb(MAC), crypt.gen_x25519_key(), 'Beacon 2'
print('OUI='..hexb(OUI)..' DFM='..DFM..' DP='..DP..' DM='..DM..' DN='..DN..' DH='..DH)

-- the one build_vie call that worked before: attrs = char(DFM)..fk..char(DP)..pk  (C3 style)
local attrs = string.char(DFM) .. fk .. string.char(DP) .. pk
local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
print('build_vie C3 ok='..tostring(ok))
if ok then
  print('vie type='..type(vie))
  print('vie as-bytes='..hexb(vie))
  print('vie ascii  = '..tostring(vie:sub(1,80)))
  -- is it a hex string?
  local ishex = vie:match('^%x+$') and (#vie % 2 == 0)
  print('vie looks like hex string: '..tostring(isehex))
  local candidates = {}
  candidates.raw = vie
  if ishex then candidates.unhexed = unhex(vie) end
  for lbl, v in pairs(candidates) do
    for variant in ipairs({{lbl..'-full', v}, {lbl..'-noOUI', v:sub(4)}, {lbl..'-noOUItype', v:sub(5)}}) do
      local nm, vv = variant[1], variant[2]
      local ok2, res = pcall(onbd.parse_agent_scan_vie, vv)
      local desc
      if ok2 and type(res)=='table' then
        local ks={} for k in pairs(res) do ks[#ks+1]=k end
        desc='PARSE OK keys={'..table.concat(ks,',')..' fmac='..tostring(res.factory_mac)..' pklen='..tostring(type(res.pubkey)=='string' and #res.pubkey or 'n/a')
      elseif ok2 then
        desc='returned '..type(res)..': '..tostring(res):sub(1,40)
      else
        desc='ERR '..tostring(res):sub(1,60)
      end
      print(string.format('parse(%s) -> %s', nm, desc))
      if ok2 and type(res)=='table' and res.factory_mac then
        print('WINNER ' .. nm .. ' raw=' .. hexb(v))
        io.open('/tmp/_vie_win.txt','w'):write(hexb(v))
      end
    end
  end
end
-- also try parse with attrs-only (no type byte)
local attrs2 = string.char(DFM)..fk..string.char(DP)..pk
for nm, vv in pairs({attrs2_only=attrs2, attrs2_withtype=string.char(onbd.OUI_TYPE_AGENT_SCAN)..attrs2}) do
  local ok3, res3 = pcall(onbd.parse_agent_scan_vie, vv)
  print(string.format('parse(%s) -> %s', nm, ok3 and (type(res3)=='table' and 'TABLE '..tostring(res3.factory_mac) or 'non-table '..tostring(res3)) or ('ERR '..tostring(res3):sub(1,50))))
end
print('RT_DONE')
"""
rc, out, err = b.run("cat > /tmp/_rt.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_rt.lua 2>&1; rm -f /tmp/_rt.lua" % LUA, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err[:300])
b.close()
print("DONE")

