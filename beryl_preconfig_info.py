"""Read-only: what does the gate actually see?
1) ubus gl-mesh preconfig_info  (sanctioned view: factory_macs / allowed_factory_macs / preconfig_state)
2) the device_macs_enc node: exists? readable? writable? current bytes.
3) lfactory get_encrypted_macs via eco (what the Lua layer sees).
NO writes."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] ubus gl-mesh preconfig_info ==")
print(bsh("ubus call gl-mesh preconfig_info 2>&1"))

print("\n== [2] device_macs_enc node ==")
print(bsh("ls -la /proc/device-tree/gl-hw/factory_data/ 2>/dev/null"))
print("-- content (od) --")
print(bsh("od -A x -t x1z /proc/device-tree/gl-hw/factory_data/device_macs_enc 2>/dev/null | head -10"))
print("-- size --")
print(bsh("wc -c < /proc/device-tree/gl-hw/factory_data/device_macs_enc 2>/dev/null"))
print("-- writable? (test with touch on the same fs, NOT the node) --")
print(bsh("[ -w /proc/device-tree/gl-hw/factory_data/device_macs_enc ] && echo WRITABLE || echo NOT-writable"))
print("-- also check the sysfs twin --")
print(bsh("ls -la /sys/firmware/devicetree/base/gl-hw/factory_data/ 2>/dev/null | head -12"))

print("\n== [3] eco lfactory.get_encrypted_macs (Lua-layer view) ==")
LUA = r"""
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local ok, lf = pcall(require, 'lfactory')
print('require lfactory: ' .. tostring(ok))
if ok then
  local o, m = pcall(lf.get_encrypted_macs)
  print('get_encrypted_macs ok=' .. tostring(o))
  if o and type(m)=='table' then
    for i,v in ipairs(m) do print('  ['..i..'] ' .. tostring(v)) end
    print('count=' .. #m)
  else
    print('  -> ' .. tostring(m))
  end
end
"""
print(bsh("cat > /tmp/_lf.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_lf.lua 2>&1; rm -f /tmp/_lf.lua" % LUA, t=40))

print("\n== [4] eco gl.mesh_preconfig.get_factory_macs (full) ==")
LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local ok, pc = pcall(require, 'gl.mesh_preconfig')
print('require gl.mesh_preconfig: ' .. tostring(ok))
if ok then
  local o, r = pcall(pc.get_factory_macs)
  print('get_factory_macs ok=' .. tostring(o) .. ' -> ' .. require('eco.encoding.hex') .. '')
end
"""
# simpler: just print the table
LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local ok, pc = pcall(require, 'gl.mesh_preconfig')
print('require: ' .. tostring(ok))
if ok then
  local o, r = pcall(pc.get_factory_macs)
  print('get_factory_macs ok=' .. tostring(o))
  if o and type(r)=='table' then
    local m = r.macs or {}
    print('macs count=' .. #m)
    for i,v in ipairs(m) do print('  ['..i..'] ' .. tostring(v)) end
  end
end
"""
print(bsh("cat > /tmp/_lf2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_lf2.lua 2>&1; rm -f /tmp/_lf2.lua" % LUA2, t=40))

b.close()
print("\nDONE")
