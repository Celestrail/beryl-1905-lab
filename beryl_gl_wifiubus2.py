"""beryl_gl_wifiubus2.py - clean standalone ubus WiFi. subscription event test.
Subscribe 'WiFi.' on the UBUS channel, then kill WLD eco (sup respawns it) and watch
for the dm:object-changed Initialized event on the ubus channel. Decides the one-line
amx.lua route patch (WiFi -> ubus) vs the USP fix.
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
local eco = require 'eco'
local time = require 'eco.time'
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local UBUS = 'ubus:/var/run/ubus/ubus.sock'
local fd, err = core.connect(UBUS)
print(string.format('[U] connect ubus fd=%s err=%s', tostring(fd), tostring(err)))
if not fd then os.exit(1) end
local cid, s1 = core.subscribe(UBUS, 'WiFi.', nil, nil, nil)
print(string.format('[U] sub WiFi. ubus -> cid=%s err=%s', tostring(cid), tostring(s1)))
local evs = 0
local function pump()
  for i = 1, 40 do
    for _ = 1, 60 do
      local core_id, method, msg = core.next_event()
      if core_id then
        evs = evs + 1
        if evs <= 12 or (method == 'dm:object-changed' and msg and msg.parameters and msg.parameters.Initialized ~= nil) then
          print(string.format('[U] ev%d core=%s %s path=%s Initialized=%s', evs, tostring(core_id), tostring(method), tostring(msg and msg.path), tostring(msg and msg.parameters and msg.parameters.Initialized)))
        end
      else
        time.sleep(0.02)
      end
    end
    time.sleep(0.5)
  end
end
print('[U] pumping ~25s (kill WLD mid-window)')
eco.run(pump)
print('[U] total events=' .. evs)
os.exit(0)
'''
stdin, stdout, _ = b.client.exec_command("cat > /tmp/wifi_ubus_test2.lua")
stdin.write(test.encode()); stdin.channel.shutdown_write()
time.sleep(1)

wp = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("wld eco now:", wp, "- starting subscriber, killing WLD at ~6s in")
_so, th, _se = b.client.exec_command("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/wifi_ubus_test2.lua 2>&1", timeout=90)
time.sleep(6)
R("kill %s 2>/dev/null" % wp, t=15)
out = th.read().decode(errors="replace")
print(out)

print("\n== [2] WLD back + gl-mesh untouched ==")
print(R("echo wld-now=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '); ubus call gl-mesh status 2>&1 | grep -a 'initialized'; echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
print("\nDONE-WIFIUBUS2 (ubus WiFi. sub event flow -> decides route patch)")
b.close()
