"""beryl_gl_dmset.py - READ-ONLY. Test the exact AMX DM SET syntax for Device.1.Initialized.
 [1] standalone eco: try all plausible AMX DM-set API forms
 [2] current ODL state of Device[].Initialized (writable or %read-only?)
 [3] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local UBUS = 'ubus:/var/run/ubus/ubus.sock'
local fd, e0 = core.connect(UBUS)
print('[S] ubus fd='..tostring(fd)..' err='..tostring(e0))
if fd then
  local P = 'X_PRPLWARE-COM_WiFiController.Network.Device.1.'
  -- Form 1: core.call(uri, path, 'Initialized', {true})
  local r1, e1 = pcall(core.call, UBUS, P, 'Initialized', {true})
  print('[S] form1 Initialized {true}: ok='..tostring(r1)..' val='..tostring(r1)..' err='..tostring(e1))
  -- Form 2: core.call(uri, path, '_set', {Initialized = true})
  local r2, e2 = pcall(core.call, UBUS, P, '_set', {Initialized = true})
  print('[S] form2 _set {Initialized=true}: ok='..tostring(r2)..' val='..tostring(r2)..' err='..tostring(e2))
  -- Form 3: core.call(uri, path, 'set', {Initialized = true})
  local r3, e3 = pcall(core.call, UBUS, P, 'set', {Initialized = true})
  print('[S] form3 set {Initialized=true}: ok='..tostring(r3)..' val='..tostring(r3)..' err='..tostring(e3))
  -- Read back
  local r4, e4 = pcall(core.call, UBUS, P..'Initialized', 'get', {})
  print('[S] read-back Initialized: ok='..tostring(r4)..' val='..tostring(r4)..' err='..tostring(e4))
  core.disconnect(UBUS)
end
os.exit(0)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/dmset.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [1] DM-set syntax tests (which form works?) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/dmset.lua 2>&1 | head -20", t=40)[0])

print("\n== [2] ODL current Device[].Initialized state ==")
print(R("grep -n 'Initialized' /etc/amx/wld/controller.odl", t=15)[0])

print("\n== [3] guard + health ==")
print(R("echo badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-DMSET (which API form sets the property -> bridge code is finalized)")
b.close()
