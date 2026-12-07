"""Pass A v4: cmdu_from parsed OK -> now walk its TLVs via the real API and dump
vendor VIEs (CNTR_PUBKEY = pubkey + salt). Read-only."""
import sys, os, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
L4 = TEMPLATE[16:]

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

local fh = io.open('/tmp/_tpl_l4.hex','r'); local hx = (fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok then print('cmdu_from failed: ' .. tostring(c)); return end

print('== cmdu object: metatable methods ==')
local mt = getmetatable(c)
if mt and mt.__index then
  for k,v in pairs(mt.__index) do
    if type(v)=='function' then print('  method ' .. k) end
  end
end
print('== cmdu fields ==')
for k,v in pairs(c) do print('  ' .. k .. ' = ' .. type(v)) end
"""
print(bsh("cat > /tmp/_c4.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_c4.lua 2>&1; rm -f /tmp/_c4.lua" % LUA, t=60))

LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local fh = io.open('/tmp/_tpl_l4.hex','r'); local hx = (fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok then print('parse failed'); return end

-- discover tlvs accessor: try common names
local tl = c.get_tlv and c:get_tlv() or c.tlvs and c:tlvs() or c.tlv_list and c:tlv_list()
print('tlv accessor -> ' .. type(tl))
-- if accessor unknown, fall back to manual walk (header 6 bytes, TLV type1 len2be)
local p = 7
while p + 3 <= #raw do
  local t = raw:byte(p); local ln = raw:byte(p+1)*256 + raw:byte(p+2)
  io.write(string.format('TLV type=%d (0x%02x) len=%d', t, t, ln))
  if t == 11 and ln > 3 then
    local val = raw:sub(p+3, p+2+ln)
    local vp = 1
    while vp + 5 <= #val do
      local oui = val:sub(vp, vp+3)
      local vt  = val:byte(vp+4)
      local vl  = val:byte(vp+5)
      local attrs = val:sub(vp+6, vp+5+vl)
      print(string.format('   VIE oui=%s type=%d (0x%02x) len=%d attrs=%s',
            hexb(oui), vt, vt, vl, hexb(attrs):sub(1,120)))
      if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
        local ap = 1
        while ap + 1 <= #attrs do
          local at = attrs:byte(ap); ap = ap+1
          if at == onbd.DATA_TYPE_PUBKEY then print('      CNTR_PUBKEY='..hexb(attrs:sub(ap,ap+31))) ap=ap+32
          elseif at == onbd.DATA_TYPE_SALT then print('      CNTR_SALT  ='..hexb(attrs:sub(ap,ap+31))) ap=ap+32
          else print('      (attr type '..at..' skipped)'); break end
        end
      end
      vp = vp + 6 + vl
      if vp > #val then break end
    end
  end
  p = p + 3 + ln
  if p > #raw then break end
end
"""
print("\n== VIE dump ==")
print(bsh("cat > /tmp/_c5.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_c5.lua 2>&1; rm -f /tmp/_c5.lua" % LUA2, t=60))

b.close()
print("\nDONE")
