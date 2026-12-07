"""Extract controller's real CNTR_PUBKEY (x25519 pubkey + salt) from its own
broadcast, using Beryl's module. Read-only, no frames.
Layout learned: on-wire VIE = OUI(3) + OUI_TYPE(1) + LEN(1) + attrs(LEN);
attrs = DATA_TYPE_PUBKEY(1)+32B + DATA_TYPE_SALT(2)+32B. Cross-check with
onbd.build_pubkey_vie_hex sentinel."""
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

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

local fh = io.open('/tmp/_vend.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local vend = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
print('vend bytes=' .. #vend)

local vp = 1; local found=false
while vp + 5 <= #vend do
  local oui = vend:sub(vp, vp+3)
  local otype = vend:byte(vp+4)
  local olen  = vend:byte(vp+5)
  local attrs = vend:sub(vp+6, vp+5+olen)
  io.write(string.format('VIE@%d oui=%s type=%d olen=%d', vp-1, hexb(oui), otype, olen))
  if otype == onbd.OUI_TYPE_CNTR_PUBKEY then
    print('  attrs_full=' .. hexb(attrs))
    -- attrs expected: 01 <32B pubkey> 02 <32B salt>
    local ap = 1
    while ap + 1 <= #attrs do
      local at = attrs:byte(ap); ap = ap + 1
      if at == onbd.DATA_TYPE_PUBKEY then print('  ctrl_pubkey=' .. hexb(attrs:sub(ap, ap+31))) ap = ap + 32
      elseif at == onbd.DATA_TYPE_SALT then print('  ctrl_salt  =' .. hexb(attrs:sub(ap, ap+31))) ap = ap + 32
      else print('  (attr ' .. at .. ' skipped)'); break end
    end
    found = true
  else
    print(' attrs_head=' .. hexb(attrs):sub(1,48))
  end
  vp = vp + 6 + olen
  if vp > #vend then break end
end
print('cntr_pubkey_found=' .. tostring(found))
"""
print("== vendor VIE walk + CNTR_PUBKEY extract ==")
print(bsh("cat > /tmp/_ck2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ck2.lua 2>&1; rm -f /tmp/_ck2.lua" % LUA, t=60))

b.close()
print("\nDONE")
