"""beryl_gl_uspmatrix.py - READ-ONLY. USP subscribe matrix: which paths activate on the USP channel?
Also dump what the server (WLD) side logs when each subscribe is attempted.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

test = r'''
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local fd, err = core.connect('usp:/var/run/pwhm_usp.sock')
print(string.format('[M] connect usp fd=%s err=%s', tostring(fd), tostring(err)))
if not fd then os.exit(1) end
local paths = {
  'WiFi.',
  'WiFi.AccessPoint.',
  'WiFi.AccessPoint.1.',
  'WiFi.Radio.1.',
  'WiFi.EndPoint.',
  'X_PRPLWARE-COM_WiFiController.',
  'X_PRPLWARE-COM_WiFiController.Network.Device.',
  'WiFi.SSID.',
}
for _, p in ipairs(paths) do
  local cid, e2 = core.subscribe('usp:/var/run/pwhm_usp.sock', p, nil, 1, nil)
  print(string.format('[M] sub %-50s -> cid=%s err=%s', p, tostring(cid), tostring(e2)))
end
print('[M] done')
os.exit(0)
'''
stdin, stdout, _ = b.client.exec_command("cat > /tmp/usp_matrix.lua")
stdin.write(test.encode()); stdin.channel.shutdown_write()
time.sleep(1)
print("\n== [1] USP subscribe matrix ==")
print(R("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/usp_matrix.lua 2>&1", t=40)[0])

print("\n== [2] WLD server-side reaction ==")
print(R("tail -8 /var/log/gl-mesh-wld 2>/dev/null; echo ---sup---; tail -4 /var/log/gl-wldsup.log", t=20)[0])

print("\n== [3] REPORT4 poll (PC) ==")
f = os.path.join(os.getcwd(), "wld_disasm", "REPORT4.md")
print("REPORT4:", os.path.exists(f), os.path.getsize(f) if os.path.exists(f) else 0)

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-USPMATRIX")
b.close()
