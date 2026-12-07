"""beryl_gl_coredirs.py - READ-ONLY.
 [1] how is `core` obtained in amx.lua (require name)
 [2] does WLD's USP broker create /var/run/usp auth socket? (check WLD maps + any /var/run/usp)
 [3] clean live test: require the SAME core module gl-mesh uses, connect to WLD USP, DM GET WiFi
 [4] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] core require line in amx.lua ==")
print(R("grep -n \"core\" " + A + " | grep -i 'require\\|= core\\|local core' | head; echo ---require-all---; grep -n 'require' " + A + " | head -12", t=30)[0])

print("\n== [2] /var/run/usp tree (did WLD broker create it?) + WLD usp maps ==")
print(R("find /var/run/usp 2>&1 | head; echo ---wldmaps-usp---; pid=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1); grep -a 'usp\\|libuspi' /proc/$pid/maps | awk '{print $NF}' | sort -u", t=30)[0])

print("\n== [3] clean live USP connect test using gl-mesh's own require chain ==")
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local log = require 'eco.log'
log.set_level('DEBUG')
local amx = require 'gl.mesh.amx'
-- expose what M offers
print('[T] M keys:')
for k,_ in pairs(amx) do io.write('  ' .. k .. ' ') end
print('')
-- attempt the exact DM GET core.lua does
local ok, r, err = pcall(function() return amx.get('WiFi','Initialized') end)
print('[T] amx.get(WiFi,Initialized) ok=' .. tostring(ok) .. ' r=' .. tostring(r) .. ' err=' .. tostring(err))
ok, r, err = pcall(function() return amx.get('WiFi.EndPoint','ConnectionStatus') end)
print('[T] amx.get(WiFi.EndPoint,ConnectionStatus) ok=' .. tostring(ok) .. ' r=' .. tostring(r) .. ' err=' .. tostring(err))
-- try call form
ok, r, err = pcall(function() return amx.call('WiFi.', 'Initialized', {}) end)
print('[T] amx.call(WiFi.,Initialized) ok=' .. tostring(ok) .. ' r=' .. tostring(r) .. ' err=' .. tostring(err))
os.exit(0)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/amx_live_test.lua", timeout=30)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
P = None
print("running eco with gl-mesh LD path (5s timeout guard)...")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 8 /usr/bin/eco /tmp/amx_live_test.lua 2>&1 | head -50", t=30)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-CORE (exact USP connect/get error from gl-mesh's own module -> the final one-line patch is nameable)")
b.close()
