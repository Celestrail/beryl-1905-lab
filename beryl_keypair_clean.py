"""CLEAN keypair extraction. The live 0x0004 L4 (407B vendor TLV) is local:
_live4_l4.hex (re-parsed with correct offset, from beryl_f5.pcap, post-restart keypair).
Push it to Beryl and run ONE clean Lua: cmdu_from -> get_tlv(11) ->
(a) parse_single_pubkey_vie at every offset, (b) manual VIE walk under both
LEN(1)/LEN(2BE) models hunting OUI_TYPE_CNTR_PUBKEY(1). Save pk/salt to /tmp.
NO frames. Small + careful Lua (no vararg '...', no :format on strings)."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

L4HEX = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
print("local 0x0004 L4 len(chars)=%d head=%s" % (len(L4HEX), L4HEX[:24]))

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== push L4 to Beryl ==")
print(bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4HEX, t=30))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s)
  if type(s) ~= 'string' then return 'NA(' .. tostring(s) .. ')' end
  local t = {}
  for i = 1, #s do t[#t+1] = string.format('%02x', s:byte(i)) end
  return table.concat(t)
end
local function hex2b(h)
  return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end))
end

local fh = io.open('/tmp/_live4.hex','r')
local hx = (fh:read('*a') or ''):gsub('%s','')
fh:close()
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c) ~= 'table' then
  print('cmdu_from failed: ' .. tostring(c))
  return
end
local v = c:get_tlv(11)
if type(v) ~= 'string' then
  print('vendor tlv type=' .. type(v))
  return
end
print('vendor len=' .. #v)
print('vendor full=' .. hexb(v))

-- (a) sliding parser
local found = false
for off = 1, math.min(120, #v - 40) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, v:sub(off))
  if o and type(a1) == 'string' and #a1 == 32 and type(a2) == 'string' and #a2 == 32 then
    print('HIT-slide@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    local f1 = io.open('/tmp/_ctr_pk.hex','w'); f1:write(hexb(a1)); f1:close()
    local f2 = io.open('/tmp/_ctr_salt.hex','w'); f2:write(hexb(a2)); f2:close()
    print('SAVED /tmp/_ctr_pk.hex + /tmp/_ctr_salt.hex')
    found = true
    break
  end
end

-- (b) manual walk, both models, looking for OUI_TYPE_CNTR_PUBKEY(1)
if not found then
  print('-- model M1: OUI(3) once, then TYPE(1)+LEN(2BE)+DATA --')
  local p = 1
  while p + 3 <= #v do
    local ty = v:byte(p)
    local ln = v:byte(p+1)*256 + v:byte(p+2)
    local data = v:sub(p+3, p+2+ln)
    io.write(string.format('M1@%d type=%d len=%d head=%s', p-1, ty, ln, hexb(data):sub(1,32)))
    if ty == onbd.OUI_TYPE_CNTR_PUBKEY and ln == 66 then
      -- attrs = subtype(1)+val(32) twice? or DATA_TYPE+32 pairs
      local ap = 1
      while ap + 33 <= #data do
        local st = data:byte(ap)
        print(string.format('   M1 pubkey-vie attr st=%d val=%s', st, hexb(data:sub(ap+1, ap+32))))
        ap = ap + 33
      end
    end
    print()
    p = p + 3 + ln
    if p + 3 > #v + 10 then break end
  end
  print('-- model M2: OUI(3) once, then TYPE(1)+LEN(1)+DATA --')
  p = 1
  while p + 2 <= #v do
    local ty = v:byte(p)
    local ln = v:byte(p+1)
    local data = v:sub(p+2, p+1+ln)
    io.write(string.format('M2@%d type=%d len=%d head=%s', p-1, ty, ln, hexb(data):sub(1,32)))
    if ty == onbd.OUI_TYPE_CNTR_PUBKEY and ln == 66 then
      local ap = 1
      while ap + 33 <= #data do
        local st = data:byte(ap)
        print(string.format('   M2 pubkey-vie attr st=%d val=%s', st, hexb(data:sub(ap+1, ap+32))))
        ap = ap + 33
      end
    end
    print()
    p = p + 2 + ln
    if p + 2 > #v + 10 then break end
  end
end
"""
print("\n== run clean parse ==")
print(bsh("cat > /tmp/_kpx.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_kpx.lua 2>&1; rm -f /tmp/_kpx.lua" % LUA, t=90))

print("\n== pull keypair (if saved) ==")
pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUB :", pk or "(none)")
print("CTR_SALT:", salt or "(none)")
if pk and salt:
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)
    print("saved to PC workspace")

b.close()
print("\nDONE")
