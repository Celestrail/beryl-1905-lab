"""beryl_gl_usplive2.py - READ-ONLY. Live USP connect test, fixed API. No restarts."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=30)[0])

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
-- load both backend dirs like amx.lua does
for _, dir in ipairs({ '/usr/bin/mods/amxb/', '/usr/bin/mods/usp/' }) do
    local loaded, failures = core.load_backend_dir(dir)
    print('[T] backend ' .. dir .. ' loaded=' .. tostring(loaded) .. ' failures=' .. tostring(failures))
end
-- now connect to the WLD USP socket
local fd, err = core.connect('usp:/var/run/pwhm_usp.sock')
if fd then
    print('[T] USP CONNECT OK fd=' .. tostring(fd))
    local result, rerr = core.call('usp:/var/run/pwhm_usp.sock', 'WiFi.', 'Initialized', {})
    print('[T] DM GET WiFi.Initialized -> ' .. tostring(result) .. ' err=' .. tostring(rerr))
    core.disconnect('usp:/var/run/pwhm_usp.sock')
    print('[T] disconnected')
else
    print('[T] USP CONNECT FAILED: ' .. tostring(err))
end
-- for comparison, ubus connect still works?
local fd2, err2 = core.connect('ubus:/var/run/ubus/ubus.sock')
print('[T] ubus connect fd=' .. tostring(fd2) .. ' err=' .. tostring(err2))
if fd2 then core.disconnect('ubus:/var/run/ubus/ubus.sock') end
os.exit(0)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/usp_live2.lua", timeout=30)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [1] live USP connect test (8s timeout) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 8 /usr/bin/eco /tmp/usp_live2.lua 2>&1 | head -60", t=40)[0])

print("\n== [2] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-USPLIVE2 (exact connect/DM error = the patch spec)")
b.close()
