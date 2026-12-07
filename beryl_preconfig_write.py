"""Writability test via GL's sanctioned API ONLY (no raw MTD dd).
set_factory_mac for both beacons, read back through 3 layers, then preconfig_info.
Reversible: we can clear via reset_nodes / re-seed; RAM-side reverts on reboot."""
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

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local pc = require 'gl.mesh_preconfig'
-- current
local r0 = pc.get_factory_macs()
print('before count=' .. #r0.macs)
-- seed both beacons
local o1, r1 = pcall(pc.set_factory_mac, 'MAC_17')
print('set 193 ok=' .. tostring(o1) .. ' ret=' .. tostring(r1))
local o2, r2 = pcall(pc.set_factory_mac, 'MAC_24')
print('set 195 ok=' .. tostring(o2) .. ' ret=' .. tostring(r2))
local r = pc.get_factory_macs()
print('after count=' .. #r.macs)
for i,v in ipairs(r.macs) do print('  ['..i..'] ' .. tostring(v)) end
-- raw C layer
local lf = require 'lfactory'
local o3, m3 = pcall(lf.get_encrypted_macs)
print('lfactory.get_encrypted_macs ok=' .. tostring(o3) .. ' -> ' .. tostring(m3))
"""
print("== [1] seed via gl.mesh_preconfig.set_factory_mac ==")
print(bsh("cat > /tmp/_seed.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_seed.lua 2>&1; rm -f /tmp/_seed.lua" % LUA, t=60))

print("\n== [2] preconfig_info now ==")
print(bsh("ubus call gl-mesh preconfig_info 2>&1"))

print("\n== [3] did a backing node appear? ==")
print(bsh("ls -la /proc/device-tree/gl-hw/factory_data/ 2>/dev/null | grep -iE 'enc|mac' | head; echo '---'; ls /proc/device-tree/gl-hw/factory_data/ 2>/dev/null"))

b.close()
print("\nDONE")

