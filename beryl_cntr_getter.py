"""Get Beryl's CNTR_PUBKEY+SALT authoritatively (in-memory) + learn the exact
pubkey-VIE byte contract via a clean round-trip. Read-only, no frames."""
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

# push the STALE template vendor blob (still a valid 0x0004 from Beryl) for a parse test
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

print('===== [1] ALL onbd fields (tables too) =====')
for k,v in pairs(onbd) do
  local s = type(v)
  if s=='table' then s='table['..#(v)..']' end
  print('  '..k..' = '..s)
end

print('===== [2] try in-memory CNTR vie getters =====')
local names = {'cntr_get_vies','cntr_get_pubkey','cntr_get_pubkey_vie','get_cntr_vies',
               'cntr_pubkey_vie','get_pubkey_vie','cntr_pubkeys'}
for _,n in ipairs(names) do
  local f = onbd[n]
  if f ~= nil then
    local o, r1, r2, r3 = pcall(f)
    print('  '..n..' exists -> ok='..tostring(o))
    if o then
      for _,x in ipairs({r1,r2,r3}) do
        if x~=nil then print('      ret '..tostring(x and #x or '') .. ' = ' .. hexb(x)) end
      end
    end
  end
end

print('===== [3] clean round-trip: build pubkey VIE, parse back =====')
-- 32-byte pubkey + 32-byte salt as RAW binary (builder likely wants binary or hex; try binary first)
local pk = string.rep('\x42', 32)   -- 0x42 x32
local salt = string.rep('\x7a', 32)  -- 0x7a x32
local o1, out = pcall(onbd.build_pubkey_vie_hex, pk, salt)
print('  build(bin) ok='..tostring(o1)..' out='..(tostring(out)))
if o1 and type(out)=='string' then
  print('  built len(chars)='..#out)
  -- parse with each plausible input form
  local forms = {
    bin  = out,                          -- if build returned binary
    hex  = out,                          -- if build returned hex, parse as hex-string
  }
  for name, arg in pairs(forms) do
    local o2, a1, a2 = pcall(onbd.parse_single_pubkey_vie, arg)
    print(('  parse[%s] ok=%s pk=%s salt=%s'):format(name, tostring(o2),
        (a1 and hexb(a1) or tostring(a1)), (a2 and hexb(a2) or tostring(a2))))
  end
end
-- also try the hex-string build form
local pkh = string.rep('42', 64)
local slh = string.rep('7a', 64)
local o3, out3 = pcall(onbd.build_pubkey_vie_hex, pkh, slh)
print('  build(hex) ok='..tostring(o3)..' out='..(tostring(out3)))
if o3 and type(out3)=='string' then
  print('  built(hex) chars='..#out3)
  local o4, b1, b2 = pcall(onbd.parse_single_pubkey_vie, out3)
  print(('  parse(build-hex-out) ok=%s pk=%s salt=%s'):format(tostring(o4),
      (b1 and hexb(b1) or tostring(b1)), (b2 and hexb(b2) or tostring(b2))))
  local o5, c1, c2 = pcall(onbd.parse_single_pubkey_vie,
      (out3:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)))
  print(('  parse(build-hex-out as bin) ok=%s pk=%s salt=%s'):format(tostring(o5),
      (c1 and hexb(c1) or tostring(c1)), (c2 and hexb(c2) or tostring(c2))))
end
"""
print(bsh("cat > /tmp/_gv.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_gv.lua 2>&1; rm -f /tmp/_gv.lua" % LUA, t=60))

b.close()
print("\nDONE")
