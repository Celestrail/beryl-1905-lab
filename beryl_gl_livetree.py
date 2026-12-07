"""beryl_gl_livetree.py - READ-ONLY. Inspect the LIVE ubus-DM tree under the path gl-mesh subscribes.
 [1] standalone eco: DM read of X_PRPLWARE-COM_WiFiController.Network (what live objects exist?)
 [2] DM read of ...Network.Device / .Device.1 / .Device.1.Initialized
 [3] ubus list | grep for Network.Device objects (which object paths are actually published)
 [4] WLD log: ODL parse warnings for my Device[] edit
 [5] core.lua strings: who calls query_initialized (trigger context)
 [6] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard + pids ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local fd, err = core.connect('ubus:/var/run/ubus/ubus.sock')
print('[L] ubus fd='..tostring(fd)..' err='..tostring(err))
if fd then
  local paths = {
    'X_PRPLWARE-COM_WiFiController.Network.',
    'X_PRPLWARE-COM_WiFiController.Network.Device.',
    'X_PRPLWARE-COM_WiFiController.Network.Device.1.',
    'X_PRPLWARE-COM_WiFiController.Network.Device.1.Initialized',
    'X_PRPLWARE-COM_WiFiController.Network.ID',
    'X_PRPLWARE-COM_WiFiController.',
  }
  for _, p in ipairs(paths) do
    local ok, r, e2 = pcall(core.call, 'ubus:/var/run/ubus/ubus.sock', p, 'get', {})
    print('[L] get '..p..' -> ok='..tostring(ok)..' val='..tostring(r)..' err='..tostring(e2))
  end
  core.disconnect('ubus:/var/run/ubus/ubus.sock')
end
os.exit(0)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/livetree.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [1/2] live DM tree under gl-mesh's subscribed path (ubus channel) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/livetree.lua 2>&1 | head -30", t=40)[0])

print("\n== [3] ubus object paths published under the COM alias (grep Network/Device) ==")
print(R("ubus list 2>/dev/null | grep -a 'X_PRPLWARE-COM' | grep -ai 'Network\\|Device\\|WiFiController' | head -25; echo ---count---; ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=30)[0])

print("\n== [4] WLD ODL parse log (my Device[] edit visible?) ==")
print(R("grep -aiE 'warning|error|Device|Initialized|parse|odl' /var/log/gl-mesh-wld 2>/dev/null | tail -12; echo ---sup---; tail -8 /var/log/gl-wldsup.log 2>/dev/null", t=25)[0])

print("\n== [5] core.lua: query_initialized call context ==")
C = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/core.lua"
print(R("strings " + C + " | grep -an -B4 -A4 'query_initialized' | head -40", t=30)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-LIVETREE (does a live object exist under ...Network.Device? -> event path is structurally reachable or not)")
b.close()
