"""Pass A v5: iterate cmdu.tlv table; dump vendor VIEs -> CNTR pubkey+salt. Read-only."""
import sys, os, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])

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
if not ok then print('parse failed: ' .. tostring(c)); return end

print('cmdu type=' .. tostring(c.type) .. ' tlv table type=' .. type(c.tlv))
-- shape of c.tlv entries
local n = 0
for k,v in pairs(c.tlv) do n = n+1; if n <= 3 then print('  tlv[' .. k .. '] -> ' .. type(v)) end end
print('tlv entries=' .. n)

local function dump_vie_body(body, label)
  -- body = OUI(3)+OUI_TYPE(1)+LEN(1)+attrs(LEN)  (single VIE) OR concat of several
  local vp = 1
  while vp + 5 <= #body do
    local oui = body:sub(vp, vp+3)
    local vt  = body:byte(vp+4)
    local vl  = body:byte(vp+5)
    local attrs = body:sub(vp+6, vp+5+vl)
    print(string.format('  %s VIE oui=%s type=%d (0x%02x) len=%d', label, hexb(oui), vt, vt, vl))
    if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
      local ap = 1
      while ap + 1 <= #attrs do
        local at = attrs:byte(ap); ap = ap+1
        if at == onbd.DATA_TYPE_PUBKEY then print('      CNTR_PUBKEY=' .. hexb(attrs:sub(ap,ap+31))) ap = ap+32
        elseif at == onbd.DATA_TYPE_SALT then print('      CNTR_SALT  =' .. hexb(attrs:sub(ap,ap+31))) ap = ap+32
        else print('      (attr type ' .. at .. ' len ' .. #attrs .. ' skipped)'); break end
      end
    elseif vt == onbd.OUI_TYPE_AGENT_SCAN then
      print('      (agent-scan VIE; attrs=' .. hexb(attrs):sub(1,80) .. ')')
    end
    vp = vp + 6 + vl
    if vp > #body then break end
  end
end

-- walk c.tlv: entries may be tables {type=, data=} or objects
for k, tlv in pairs(c.tlv) do
  local ty, data
  if type(tlv) == 'table' then
    ty = tlv.type or (tlv.t and tlv.t)
    data = tlv.data or (tlv.v and tlv.v) or (tlv.get_data and tlv:get_data())
  end
  io.write(string.format('tlv[%s] type=%s', tostring(k), tostring(ty)))
  if ty == 11 and type(data)=='string' then
    print('  len=' .. #data)
    dump_vie_body(data, '[k' .. tostring(k) .. ']')
  else
    print(' ' .. (type(data)=='string' and ('len=' .. #data) or tostring(data)))
  end
end
"""
print("== cmdu.tlv walk ==")
print(bsh("cat > /tmp/_c6.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_c6.lua 2>&1; rm -f /tmp/_c6.lua" % LUA, t=60))

b.close()
print("\nDONE")
