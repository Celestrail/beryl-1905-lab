"""READ the i1905.lua source for the exact VENDOR_SPECIFIC / VIE pack+unpack layout,
and the onbd.lua build_pubkey_vie_hex, so keypair extraction is deterministic.
Then re-run extraction with the CORRECTED L4 offset (rb[14:], 386 bytes)."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== i1905.lua: is it readable source or bytecode? ==")
print(bsh("head -c 60 /usr/local/lib/lua/5.4/gl/mesh/i1905.lua | od -A x -t x1 | head -2"))
print(bsh("file /usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null; wc -c /usr/local/lib/lua/5.4/gl/mesh/i1905.lua"))

print("\n== i1905.lua: vendor / tlvs / cmdu_from / cmdu_new regions (if source) ==")
print(bsh("grep -aniE 'vendor|tlv|cmdu_from|cmdu_new|pack|fmt|xxHH|OUI|_pack|_unpack|tlvs' /usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null | head -60"))

print("\n== onbd.lua: build_pubkey_vie_hex + parse_single_pubkey_vie (source) ==")
print(bsh("head -c 60 /usr/local/lib/lua/5.4/gl/mesh/onbd.lua | od -A x -t x1 | head -2"))
print(bsh("grep -aniE 'build_pubkey_vie_hex|parse_single_pubkey_vie|pubkey|salt|OUI_TYPE_CNTR_PUBKEY|WLAN_EID|0xdd|dd48|VIE' /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | head -40"))

print("\n== corrected L4 extraction (rb[14:], 386B) on Beryl ==")
L4 = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
print("local L4 len(chars)=", len(L4))
# confirm it's the corrected one (prefix 0000 type 0004)
print("L4 head:", L4[:16])
bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4, t=30)
LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
print('raw bytes=' .. #raw .. ' head=' .. hexb(raw):sub(1,16))
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c)~='table' then print('cmdu_from failed: ' .. tostring(c)); return end
print('cmdu type=' .. tostring(c.type) .. ' flag=' .. tostring(c.flag) .. ' ntlvs=' .. tostring(c.nvl or (c.tlv and #c.tlv.tlvs)))
-- dump the FULL c.tlv structure
local function dump(t, d)
  if type(t)~='table' then return end
  for k,v in pairs(t) do
    if d>3 then return end
    if type(v)=='string' then
      print(('  %s%s len=%d %s'):format(string.rep(' ',d), tostring(k), #v, hexb(v):sub(1,48)))
    elseif type(v)=='table' then
      print(('  %s%s (table, n=%d)'):format(string.rep(' ',d), tostring(k), #v))
      dump(v, d+1)
    else
      print(('  %s%s = %s'):format(string.rep(' ',d), tostring(k), tostring(v)))
    end
  end
end
if c.tlv then print('== c.tlv =='); dump(c.tlv, 0) end
-- find the vendor(11) value: try get_tlv(11), then scan c.tlv.tlvs
local vendorval = nil
local o11, v11 = pcall(function() return c:get_tlv(11) end)
if o11 and type(v11)=='string' then vendorval = v11 end
if vendorval==nil and c.tlv and type(c.tlv.tlvs)=='table' then
  for _,x in ipairs(c.tlv.tlvs) do
    if type(x)=='table' and (x.t==11 or x.type==11 or x._type==11) then
      vendorval = x.data or x.value or x._data
      print('vendorval from tlvs[] via field=' .. tostring(x.data and 'data' or 'value'))
    end
    if type(x)=='string' then
      -- maybe tlvs is a flat string per type
      print('tlvs[] string entry len=' .. #x)
    end
  end
end
if vendorval and type(vendorval)=='string' then
  print('VENDOR value len=' .. #vendorval .. ' full=' .. hexb(vendorval):sub(1,120))
  -- the value is i1905 VIEs. Per on-wire: OUI(3)+OUI_TYPE(1)+VIE_LEN(1)+DATA(VIE_LEN), OUI repeated.
  -- Feed parse_single_pubkey_vie every plausible slice.
  local found=false
  for off=1, math.min(#vendorval-40, 120) do
    local o,a1,a2 = pcall(onbd.parse_single_pubkey_vie, vendorval:sub(off))
    if o and type(a1)=='string' and #a1==32 and type(a2)=='string' and #a2==32 then
      print('HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
      print('CTR_SALT=' .. hexb(a2))
      io.open('/tmp/_ctr_pk.hex','w'):write(hexb(a1))
      io.open('/tmp/_ctr_salt.hex','w'):write(hexb(a2))
      print('SAVED'); found=true; break
    end
  end
  if not found then print('no 32+32 hit; vendor full for decode=' .. hexb(vendorval)) end
else
  print('vendor value still not found; need i1905.lua source layout')
end
"""
print(bsh("cat > /tmp/_x.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_x.lua 2>&1; rm -f /tmp/_x.lua" % LUA, t=60))
print("\n-- keypair --")
print("CTR_PUB :", bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip() or "(none)")
print("CTR_SALT:", bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip() or "(none)")
print("\n== onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")
