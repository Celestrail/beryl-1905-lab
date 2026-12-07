"""Verify the agent-scan VIE format against Beryl's OWN parser before firing.
Loop: try candidate VIE encodings -> onbd.parse_agent_scan_vie -> if it returns factory_mac+pubkey, that's the right shape.
Then build the final VENDOR_SPECIFIC frames (type 4) + SEARCH frames (type 7) with the verified VIE, save hex to /tmp."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r=pcall(require,m) return o and r or nil end
local i1905 = req('gl.mesh.i1905'); local onbd = req('gl.mesh.onbd'); local utils = req('gl.mesh.utils'); local crypt = req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local OUI = utils.get_gl_mesh_oui()
local DFM, DP = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

local MAC = 'MAC_17'
local fk = macb(MAC)
local pk = crypt.gen_x25519_key()
print('OUI='..hexb(OUI))
-- dump parse function source hints: is parse_agent_scan_vie callable?
print('parse_agent_scan_vie type: ' .. type(onbd.parse_agent_scan_vie))

-- Candidate encodings of attrs (typed value list)
local cands = {}
-- C1: i1905-style TLVs: u16 type + u16 len + value
cands.C1 = string.pack('>I2',DFM)..string.pack('>I2',#fk)..fk..string.pack('>I2',DP)..string.pack('>I2',#pk)..pk
-- C2: u8 type + u8 len + value
cands.C2 = string.pack('BB',DFM,#fk)..fk..string.pack('BB',DP,#pk)..pk
-- C3: u8 type + value (no len, fixed sizes known to parser)
cands.C3 = string.pack('B',DFM)..fk..string.pack('B',DP)..pk
-- C4: u8 type + u16 len + value
cands.C4 = string.pack('B',DFM)..string.pack('>I2',#fk)..fk..string.pack('B',DP)..string.pack('>I2',#pk)..pk

for name, attrs in pairs(cands) do
  -- VIE = OUI + type byte + attrs  (parser likely strips OUI, reads type, then attrs)
  local vieA = OUI .. string.char(onbd.OUI_TYPE_AGENT_SCAN) .. attrs
  local vieB = string.char(onbd.OUI_TYPE_AGENT_SCAN) .. attrs
  for lbl, vie in pairs({A=vieA, B=vieB}) do
    local ok, res = pcall(onbd.parse_agent_scan_vie, vie)
    if ok and type(res)=='table' then
      print(string.format('VIE[%s/%s] PARSE OK keys: %s', name, lbl, (function() local ks={} for k in pairs(res) do ks[#ks+1]=k end return table.concat(ks,',') end)()))
      print('  factory_mac='..tostring(res.factory_mac)..' pubkey_len='..tostring(type(res.pubkey)=='string' and #res.pubkey or res.pubkey))
      if res.factory_mac and res.pubkey then
        -- save the winning format
        local fh=io.open('/tmp/_viefmt.txt','w'); fh:write(name..'/'..lbl); fh:close()
        print('WINNER: '..name..'/'..lbl)
      end
    elseif ok then
      print(string.format('VIE[%s/%s] returned non-table: %s', name, lbl, tostring(res)))
    else
      print(string.format('VIE[%s/%s] parse err: %s', name, lbl, tostring(res)))
    end
  end
end
print('VERIFY_DONE')
"""
rc, out, err = b.run("cat > /tmp/_vf.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_vf.lua 2>&1; rm -f /tmp/_vf.lua" % LUA, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err[:300])
b.close()
print("DONE")

