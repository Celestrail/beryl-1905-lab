"""READ-ONLY blueprint for the AGEN_AUTH (code-join) frame.
Dump full string pools of the joiner + controller onboarding modules so I can
build the auth frame exactly (attr order, carrying CMDU, controller verify order).
No frames fired, no writes."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

# Full readable strings of the joiner side
print("== onbd_agent.lua : ALL readable strings (order) ==")
print(bsh("strings -n 3 /usr/local/lib/lua/5.4/gl/mesh/onbd_agent.lua 2>/dev/null"))

print("\n== onbd_controller.lua : ALL readable strings (order) ==")
print(bsh("strings -n 3 /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | head -160"))

# the crypt module API (x25519_ecdh / gen_x25519_key signatures)
print("\n== crypt module function list ==")
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local c = require 'gl.mesh.crypt'
for k,v in pairs(c) do if type(v)=='function' then print('  fn '..k) end end
-- probe gen_x25519_key + x25519_ecdh signatures
local o1, a, b = pcall(c.gen_x25519_key)
print('gen_x25519_key -> ok='..tostring(o1)..' nret='..(o1 and 2 or 'err'))
if o1 then
  local hexb = function(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
  print('  out1 len='..#a..' out2 len='..#b)
  local o2, sh = pcall(c.x25519_ecdh, b, a)
  print('x25519_ecdh(priv,pub) -> ok='..tostring(o2)..' shared_len='..(o2 and #sh or tostring(sh)))
end
"""
print(bsh("cat > /tmp/_crypt.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_crypt.lua 2>&1; rm -f /tmp/_crypt.lua" % LUA, t=50))

b.close()
print("\nDONE")
