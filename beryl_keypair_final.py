"""ONE clean Beryl-side parse of the live 0x0004 (already at /tmp/_live4.hex).
Walk c.tlv (the table) + get_tlv, dump the raw vendor value, and try EVERY
plausible slice through onbd.parse_single_pubkey_vie to get CTR pubkey+salt.
No capture, no frames. If this yields the keypair, next round fires AGEN_AUTH.
If not, pivot to the firmware transplant you authorized."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

# make sure the current 0x0004 L4 is on Beryl (push the locally-saved one)
L4HEX = ""
p = r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex"
if os.path.exists(p):
    L4HEX = open(p).read().strip()
print("local L4 len(chars)=", len(L4HEX), "head=", L4HEX[:24])

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

if L4HEX:
    print(bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4HEX, t=30))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s)
  if type(s) ~= 'string' then return 'NA('..tostring(s)..')' end
  local t = {}
  for i = 1, #s do t[#t+1] = string.format('%02x', s:byte(i)) end
  return table.concat(t)
end
local function hex2b(h)
  return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end))
end
local fh = io.open('/tmp/_live4.hex','r')
local hx = (fh:read('*a') or ''):gsub('%s','')
if fh then fh:close() end
if hx == '' then print('NO /tmp/_live4.hex'); return end
local raw = hex2b(hx)
print('raw L4 bytes=' .. #raw .. ' head=' .. hexb(raw):sub(1,24))
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c) ~= 'table' then print('cmdu_from failed: ' .. tostring(c)); return end

-- what accessors exist + try all of them
print('cmdu fields: type=' .. tostring(c.type) .. ' mid=' .. tostring(c.mid) .. ' flag=' .. tostring(c.flag))
local vendorval = nil
-- get_tlv(11)
local o11, v11 = pcall(function() return c:get_tlv(11) end)
print('get_tlv(11) -> ok=' .. tostring(o11) .. ' ' .. type(v11))
if o11 and type(v11)=='string' then vendorval = v11 end
-- also c.tlv table
if c.tlv and type(c.tlv)=='table' then
  print('c.tlv entries:')
  for k, x in pairs(c.tlv) do
    if type(x)=='table' then
      print('  ['..k..'] t=' .. tostring(x.t) .. ' ty=' .. tostring(x.type) .. ' data_type=' .. type(x.data))
      if x.data and type(x.data)=='string' then
        print('      data len=' .. #x.data .. ' head=' .. hexb(x.data):sub(1,40))
        if (x.t or x.type or 0) == 11 then vendorval = x.data end
      end
    elseif type(x)=='string' then
      print('  ['..k..'] = string len=' .. #x .. ' head=' .. hexb(x):sub(1,40))
    else
      print('  ['..k..'] = ' .. tostring(x))
    end
  end
end
if vendorval == nil then print('no vendor value found via get_tlv/tlv table'); return end
print('VENDOR value len=' .. #vendorval .. ' full=' .. hexb(vendorval):sub(1,120))

-- brute: every offset, parse_single_pubkey_vie
local found = false
for off = 1, math.min(200, #vendorval - 32) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, vendorval:sub(off))
  if o and type(a1)=='string' and type(a2)=='string' then
    print('HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    local f1 = io.open('/tmp/_ctr_pk.hex','w'); f1:write(hexb(a1)); f1:close()
    local f2 = io.open('/tmp/_ctr_salt.hex','w'); f2:write(hexb(a2)); f2:close()
    print('SAVED /tmp/_ctr_pk.hex + _ctr_salt.hex')
    found = true
    break
  end
end
if not found then print('NO parse hit; dumping full vendor value for offline decode') end
"""
print("\n== Beryl-side authoritative parse ==")
print(bsh("cat > /tmp/_pv.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_pv.lua 2>&1; rm -f /tmp/_pv.lua" % LUA, t=60))

print("\n== pull keypair if saved ==")
pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUB :", pk or "(none)")
print("CTR_SALT:", salt or "(none)")
if pk and salt:
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)
    print("keypair saved to PC workspace")
print("\n== live code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")
