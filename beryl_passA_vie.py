"""Pass A (read-only): extract controller pubkey+salt from its own broadcast,
find persisted cntr keypair, refresh onbd_code. Then I compute the proof locally."""
import sys, os, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
L4 = TEMPLATE[16:]          # after L2(14)+etype(2): type(2)+mid(2)+fid(1)+flag(1)+TLVs
L4HEX = L4.hex()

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
local i1905 = require 'gl.mesh.i1905'
local onbd  = require 'gl.mesh.onbd'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

local raw = (TEMPLATE_L4_HEX:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end))
print('L4 len=' .. #raw)

local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c)~='table' then
  print('cmdu_from failed: ' .. tostring(c))
  return
end
print('cmdu type=' .. hexb(('%04x'):format(c:get_type and c:get_type() or 0)))

-- discover the TLV iteration API on the cmdu object
print('== cmdu object fields ==')
for k,v in pairs(c) do
  if k ~= '_ENV' then print('  ' .. k .. ' = ' .. type(v)) end
end
"""
LUA = LUA.replace("TEMPLATE_L4_HEX", L4HEX)
print("== [1] cmdu parse + API discovery ==")
print(bsh("cat > /tmp/_w1.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_w1.lua 2>&1; rm -f /tmp/_w1.lua" % LUA, t=60))

LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local i1905 = require 'gl.mesh.i1905'
local onbd  = require 'gl.mesh.onbd'
local hexb = function(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local raw = (TEMPLATE_L4_HEX:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end))
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c)~='table' then print('cmdu_from failed'); return end

-- manual TLV walk on the payload after 6-byte header (type2+mid2+fid1+flag1)
local p = 7
local vendor_data = nil
while p + 3 <= #raw do
  local ty = raw:byte(p, p+1)
  local ln = raw:byte(p+2, p+3) * 256 + raw:byte(p+4)
  local data = raw:sub(p+5, p+4+ln)
  p = p + 5 + ln
  print(string.format('TLV type=%d (0x%02x) len=%d', ty, ty, ln))
  if ty == 11 then   -- TLV_TYPE_VENDOR_SPECIFIC
    vendor_data = data
    print('  vendor data len=' .. #data .. ' head=' .. hexb(data):sub(1,24))
    -- walk VIEs inside: OUI(3) type(1) len(2) data(len)  [GL layout from frame builder]
    local vp = 1
    local vi = 0
    while vp + 5 <= #vendor_data do
      local oui = vendor_data:sub(vp, vp+3)
      local vtype = vendor_data:byte(vp+4)
      local vlen  = vendor_data:byte(vp+5, vp+6) * 256 + vendor_data:byte(vp+7)
      vi = vi + 1
      print(string.format('  VIE[%d] type=%d (0x%02x) len=%d data=%s', vi, vtype, vtype, vlen,
                          hexb(vendor_data:sub(vp+8, vp+7+vlen)):sub(1,96)))
      vp = vp + 8 + vlen
      if vp > #vendor_data then break end
    end
  end
end
print('OUI_TYPE_CNTR_PUBKEY=' .. tostring(onbd.OUI_TYPE_CNTR_PUBKEY) .. ' AGENT_SCAN=' .. tostring(onbd.OUI_TYPE_AGENT_SCAN) .. ' AGEN_AUTH=' .. tostring(onbd.OUI_TYPE_AGEN_AUTH))
print('DATA_TYPE_PUBKEY=' .. tostring(onbd.DATA_TYPE_PUBKEY) .. ' SALT=' .. tostring(onbd.DATA_TYPE_SALT) .. ' PROOF=' .. tostring(onbd.DATA_TYPE_PROOF) .. ' FACTORY_MAC=' .. tostring(onbd.DATA_TYPE_FACTORY_MAC))
"""
LUA2 = LUA2.replace("TEMPLATE_L4_HEX", L4HEX)
print("\n== [2] VIE walk ==")
print(bsh("cat > /tmp/_w2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_w2.lua 2>&1; rm -f /tmp/_w2.lua" % LUA2, t=60))

print("\n== [3] controller keypair persisted anywhere? ==")
print(bsh("uci show gl-mesh 2>/dev/null | grep -aiE 'pub|priv|salt|x25519' | head -5; grep -rliE 'x25519|pubkey' /etc/config /var/state /tmp 2>/dev/null | grep -aviE 'gl-mesh.bak|\\.log' | head -5"))

print("\n== [4] fresh onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))

b.close()
print("\nDONE")
