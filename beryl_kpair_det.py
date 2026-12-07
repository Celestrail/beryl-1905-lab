"""DETERMINISTIC keypair extraction, one clean Beryl call.
Reads the REAL captured 0x0004 (/tmp/_live4.hex), walks the i1905 TLVs by hand
(don't trust get_tlv), prints the exact byte layout, dumps a build_pubkey_vie_hex
sentinel template to learn VIE-internal structure, then slides
parse_single_pubkey_vie over every candidate form (raw / per-OUI / dd88-wrapped).
If CTR_PUBKEY+SALT found -> build + fire AGEN_AUTH code-join frame NOW.
No prior captures; reads only what's already on Beryl + PC."""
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

# make sure the real 0x0004 is staged (from the freshest local capture)
L4 = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
print("staging L4 chars=", len(L4), "head=", L4[:24])
bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4, t=30)

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s)
  if type(s) ~= 'string' then return 'NA('..tostring(s)..')' end
  local t = {}
  for i=1,#s do t[#t+1] = string.format('%02x', s:byte(i)) end
  return table.concat(t)
end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end

local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
print('raw L4 bytes=' .. #raw .. ' head=' .. hexb(raw):sub(1,16))

-- [A] learn the exact VIE internal layout via a sentinel build
print('== [A] build_pubkey_vie_hex sentinel template ==')
local PK = string.rep('\x11', 32)   -- known 32-byte pubkey
local ST = string.rep('\x22', 32)   -- known 32-byte salt
local o, tv = pcall(onbd.build_pubkey_vie_hex, hexb(PK), hexb(ST))
print('build ok=' .. tostring(o))
if o and type(tv)=='string' then
  print('TEMPLATE(len=' .. #tv .. ')=' .. tv)
  print('  -> PK appears at char ' .. (tv:find(hexb(PK)) or 'NO'))
  print('  -> ST appears at char ' .. (tv:find(hexb(ST)) or 'NO'))
end

-- [B] manually walk i1905 TLVs after the header, print raw vendor value
print('== [B] manual i1905 TLV walk ==')
-- i1905 L4 header = xx(2)+H(type)+H(mid)+B(fid)+B(flag) = 8 bytes; but try both 8 and 6
for skip, label in ipairs({ {8,'h8'}, {6,'h6'}, {14,'l2+h8'} }) do
  local p = raw:byte(skip+1)   -- not used; walk from byte index skip+1
  local start = skip + 1
  print('--- walk @ byte ' .. start .. ' (' .. label[2] .. ') ---')
  local i = start
  local shown = 0
  while i + 3 <= #raw and shown < 6 do
    local ty = raw:byte(i)
    local ln = raw:byte(i+1)*256 + raw:byte(i+2)
    local data = raw:sub(i+3, i+2+ln)
    io.write(string.format('TLV@%d type=%d (0x%02x) len=%d head=%s', i, ty, ty, ln, hexb(data):sub(1,24)))
    if ty == 11 then
      print('   << VENDOR value len=' .. #data)
      print('   vendor full=' .. hexb(data))
    end
    print()
    i = i + 3 + ln
    shown = shown + 1
    if i > #raw then break end
  end
end
"""
outA = bsh("cat > /tmp/_kx.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_kx.lua 2>&1; rm -f /tmp/_kx.lua" % LUA, t=60)
print(outA)
b.close()
print("\n(DONE phase 1 — will fire AGEN_AUTH in phase 2 if the layout above pins pubkey+salt)")
