"""Robust pass A: extract controller CNTR_PUBKEY (pubkey+salt) from Beryl's own
broadcast template, parsed by Beryl's module constants. Hex delivered via a FILE
(not inline) to dodge the quoting bug. Read-only."""
import sys, os, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
# i1905 L4 = after L2(14)+etype(2)+prefix? Use the 6-byte-headers-known slice:
# cmdu layout per i1905.lua: type(2) mid(2) fid(1) flag(1) TLVs... starting at offset 18
L4 = TEMPLATE[18:]
L4HEX = L4.hex()
print("L4 len=%d head=%s" % (len(L4), L4HEX[:40]))

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

# deliver hex via a plain (safe) heredoc: raw [0-9a-f], no quotes
print("== [0] write template L4 to /tmp/_tpl_l4.hex ==")
print(bsh("cat > /tmp/_tpl_l4.hex <<'H'\n%s\nH\nwc -c /tmp/_tpl_l4.hex" % L4HEX, t=30))

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

local fh = io.open('/tmp/_tpl_l4.hex','r')
local hx = fh:read('*a'); fh:close()
hx = hx:gsub('%s','')
local raw = (hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end))
print('L4 bytes=' .. #raw)
print('const CNTR_PUBKEY='..tostring(onbd.OUI_TYPE_CNTR_PUBKEY)
      ..' AGENT_SCAN='..tostring(onbd.OUI_TYPE_AGENT_SCAN)
      ..' AGEN_AUTH='..tostring(onbd.OUI_TYPE_AGEN_AUTH)
      ..' | PUBKEY='..tostring(onbd.DATA_TYPE_PUBKEY)
      ..' SALT='..tostring(onbd.DATA_TYPE_SALT)
      ..' PROOF='..tostring(onbd.DATA_TYPE_PROOF)
      ..' FACTORY_MAC='..tostring(onbd.DATA_TYPE_FACTORY_MAC)
      ..' MODEL='..tostring(onbd.DATA_TYPE_MODEL))

-- i1905 TLV: type(1) len(2,be) value(len). Walk from byte 1.
local p = 1
local TLV_VENDOR = i1905.TLV_TYPE_VENDOR_SPECIFIC or 11
print('TLV_VENDOR type=' .. tostring(TLV_VENDOR))
while p + 3 <= #raw do
  local ty = raw:byte(p)
  local ln = raw:byte(p+1)*256 + raw:byte(p+2)
  local val = raw:sub(p+3, p+2+ln)
  io.write(string.format('TLV type=%d (0x%02x) len=%d', ty, ty, ln))
  if ty == TLV_VENDOR and #val > 3 then
    -- body: concat of VIEs. Each VIE = OUI(3)+OUI_TYPE(1)+LEN(1)+attrs(LEN)
    local vp = 1
    while vp + 5 <= #val do
      local oui = val:sub(vp, vp+3)
      local vt  = val:byte(vp+4)
      local vl  = val:byte(vp+5)
      local attrs = val:sub(vp+6, vp+5+vl)
      print(string.format('   VIE oui=%s type=%d (0x%02x) len=%d attrs_head=%s',
            hexb(oui), vt, vt, vl, hexb(attrs):sub(1,60)))
      -- if it is CNTR_PUBKEY, parse attrs: PUBKEY(1)=32B, SALT(2)=32B
      if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
        local ap = 1
        while ap + 1 <= #attrs do
          local at = attrs:byte(ap); ap = ap+1
          if at == onbd.DATA_TYPE_PUBKEY then
            print('      CNTR_PUBKEY = ' .. hexb(attrs:sub(ap, ap+31))) ap = ap+32
          elseif at == onbd.DATA_TYPE_SALT then
            print('      CNTR_SALT   = ' .. hexb(attrs:sub(ap, ap+31))) ap = ap+32
          else
            print('      (unknown attr type ' .. at .. ', skipping)'); break
          end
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
print("\n== [1] VIE walk ==")
print(bsh("cat > /tmp/_w.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_w.lua 2>&1; rm -f /tmp/_w.lua" % LUA, t=60))

b.close()
print("\nDONE")
