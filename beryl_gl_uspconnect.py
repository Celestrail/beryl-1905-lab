"""beryl_gl_uspconnect.py - READ-ONLY diagnostic.
 [1] load_backends() body in amx.lua (what dir(s) does it load?)
 [2] live USP connect test: tiny eco Lua script that does core.connect(WLD_URI) and prints error
 [3] raw socket test: can we connect() to pwhm_usp.sock at OS level?
 [4] WLD log: is it logging any accept/IMTP handshake failures?
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def P(msg): print(msg)

A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] load_backends() body (lines 56-95 of amx.lua) ==")
print(R("sed -n '56,95p' " + A, t=20)[0])

print("\n== [2] live USP connect test (eco Lua, same LD path as gl-mesh) ==")
TEST_LUA = r"""
local core = require 'amx.core'
local log  = require 'eco.log'
log.set_level('DEBUG')
-- load backends the same way amx.lua does
local dirs = {'/usr/bin/mods/amxb/', '/usr/bin/mods/usp/'}
for _, dir in ipairs(dirs) do
    local ok, loaded, failures = pcall(core.load_backend_dir, dir)
    print('[TEST] load_backend_dir ' .. dir .. ' -> ok=' .. tostring(ok) .. ' loaded=' .. tostring(loaded) .. ' failures=' .. tostring(failures) .. ' err=' .. tostring(ok and '' or (loaded or failures)))
end
-- now try to connect to WLD's USP socket
local uri = 'usp:/var/run/pwhm_usp.sock'
print('[TEST] connecting to ' .. uri)
local fd, err = core.connect(uri)
if fd then
    print('[TEST] CONNECTED fd=' .. tostring(fd))
    -- try a DM GET
    local result, derr = core.call(uri, 'WiFi', 'get', {})
    print('[TEST] DM GET WiFi -> result=' .. tostring(result) .. ' err=' .. tostring(derr))
    core.disconnect(uri)
    print('[TEST] disconnected')
else
    print('[TEST] CONNECT FAILED: ' .. tostring(err))
end
-- also try the ubus path for comparison
print('[TEST] connecting to ubus:/var/run/ubus/ubus.sock')
local fd2, err2 = core.connect('ubus:/var/run/ubus/ubus.sock')
print('[TEST] ubus fd=' .. tostring(fd2) .. ' err=' .. tostring(err2))
if fd2 then core.disconnect('ubus:/var/run/ubus/ubus.sock') end
os.exit(0)
"""
P("pushing /tmp/usp_test.lua and running with gl-mesh's LD_LIBRARY_PATH...")
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/usp_test.lua", timeout=30)
s.write(TEST_LUA.encode()); s.flush(); s.channel.shutdown_write()
P(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' /usr/bin/eco /tmp/usp_test.lua 2>&1 | head -40", t=60)[0])

print("\n== [3] raw OS-level connect test ==")
print(R("echo > /dev/null; timeout 3 sh -c 'echo | nc -U /var/run/pwhm_usp.sock 2>&1' || echo 'nc-unavailable-or-refused'; "
        "timeout 3 sh -c 'echo test > /dev/null && cat /var/run/pwhm_usp.sock' 2>&1 | head -3; "
        "echo '---'; ls -la /var/run/pwhm_usp.sock", t=30)[0])

print("\n== [4] WLD log: IMTP/accept errors ==")
print(R("grep -aiE 'imtp|accept|usp|handshake|auth|reject|deny|client' /var/log/gl-wldsup.log 2>/dev/null | tail -15; "
        "echo ---wld-logger---; grep -aiE 'imtp|usp|handshake|auth|client|accept' /var/log/gl-mesh-wld 2>/dev/null | tail -10", t=30)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-USPTEST (exact connect error + load_backends dir list -> the one-line patch is now nameable)")
b.close()
