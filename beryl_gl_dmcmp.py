"""beryl_gl_dmcmp.py - READ-ONLY.
 [1] fresh gl-mesh (2543) log: did catch-up say 'completed' or 'failed' (empty response)?
 [2] standalone: does the UBUS channel serve WiFi.Initialized? (call + get forms)
 [3] standalone: does the USP channel serve it (re-confirm)?
 [4] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    return [p for p in R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()]

print("== [0] guard + pids ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])
print("gl-pids=" + ",".join(pids("boot_glmesh")))

print("\n== [1] fresh gl-mesh catch-up result (WLD-SYNC completed vs failed) ==")
print(R("grep -a 'WLD-SYNC\\|query initialized\\|query EndPoint\\|on_wld_initialized\\|mesh initialized' /var/log/gl-mesh | tail -14", t=25)[0])

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
for _, dir in ipairs({ '/usr/bin/mods/amxb/', '/usr/bin/mods/usp/' }) do
  core.load_backend_dir(dir)
end
-- UBUS channel
local fd, e1 = core.connect('ubus:/var/run/ubus/ubus.sock')
print('[U] ubus connect fd='..tostring(fd)..' err='..tostring(e1))
if fd then
  local r, gerr = pcall(core.call, 'ubus:/var/run/ubus/ubus.sock', 'WiFi.', 'Initialized', {})
  print('[U] ubus WiFi.Initialized pcall='..tostring(r)..' val='..tostring(r and r or nil)..' err='..tostring(r and gerr or gerr))
  -- try 'get' method too
  local r2, g2 = pcall(core.call, 'ubus:/var/run/ubus/ubus.sock', 'WiFi.', 'get', {})
  print('[U] ubus WiFi.get pcall='..tostring(r2)..' err='..tostring(r2 and g2 or g2))
  core.disconnect('ubus:/var/run/ubus/ubus.sock')
end
-- USP channel
local fd2, e2 = core.connect('usp:/var/run/pwhm_usp.sock')
print('[S] usp connect fd='..tostring(fd2)..' err='..tostring(e2))
if fd2 then
  local r3, g3 = pcall(core.call, 'usp:/var/run/pwhm_usp.sock', 'WiFi.', 'Initialized', {})
  print('[S] usp WiFi.Initialized pcall='..tostring(r3)..' val='..tostring(r3 and r3 or nil)..' err='..tostring(r3 and g3 or g3))
  core.disconnect('usp:/var/run/pwhm_usp.sock')
end
os.exit(0)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/dmcmp.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [2/3] standalone UBUS vs USP DM read of WiFi.Initialized ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/dmcmp.lua 2>&1 | head -30", t=40)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-DMCMP (which channel serves the value + did the live catch-up complete?)")
b.close()
