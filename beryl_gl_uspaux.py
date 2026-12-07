"""beryl_gl_uspaux.py - two standalone tests, daemons untouched.
 [T1] create /var/run/usp/sockets/authenticated/{broker_agent,broker_controller}/*_path
      (pointing at the live pwhm socket), then standalone USP subscribe WiFi. -> still err 2?
 [T2] clean ubus WiFi. event window: sub (default) -> kill wld eco -> 25s pump -> Initialized event?
 WLD stable check: only kill WLD eco AFTER T1 completes (sup respawns).
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def guard():
    return R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0]

print("== [0] guard + WLD stability (no churn?) ==")
print(guard())
print(R("grep -ac 'respawn in 4s' /var/log/gl-wldsup.log; tail -2 /var/log/gl-wldsup.log", t=20)[0])

print("\n== [T1] create /var/run/usp broker-auth tree + USP subscribe test ==")
print(R("mkdir -p /var/run/usp/sockets/authenticated/broker_agent /var/run/usp/sockets/authenticated/broker_controller && echo /var/run/pwhm_usp.sock > /var/run/usp/sockets/authenticated/broker_agent/broker_agent_path && echo /var/run/pwhm_usp.sock > /var/run/usp/sockets/authenticated/broker_controller/broker_controller_path && ls -la /var/run/usp/sockets/authenticated/broker_agent/ /var/run/usp/sockets/authenticated/broker_controller/", t=20)[0])
t1 = r'''
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local fd, err = core.connect('usp:/var/run/pwhm_usp.sock')
print(string.format('[T1] connect usp fd=%s err=%s', tostring(fd), tostring(err)))
local cid, e2 = core.subscribe('usp:/var/run/pwhm_usp.sock', 'WiFi.', nil, 1, nil)
print(string.format('[T1] subscribe WiFi. et=1 -> cid=%s err=%s', tostring(cid), tostring(e2)))
if not cid then
  local c2, e3 = core.subscribe('usp:/var/run/pwhm_usp.sock', 'WiFi.', nil, nil, nil)
  print(string.format('[T1] subscribe WiFi. default -> cid=%s err=%s', tostring(c2), tostring(e3)))
end
os.exit(0)
'''
stdin, stdout, _ = b.client.exec_command("cat > /tmp/usp_aux_test.lua")
stdin.write(t1.encode()); stdin.channel.shutdown_write()
time.sleep(1)
print(R("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/usp_aux_test.lua 2>&1", t=40)[0])

print("\n== [T2] clean ubus WiFi. event window (kill WLD mid-pump, 25s) ==")
t2 = r'''
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..package.cpath
local eco = require 'eco'
local time = require 'eco.time'
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local UBUS = 'ubus:/var/run/ubus/ubus.sock'
local fd, err = core.connect(UBUS)
print(string.format('[T2] connect ubus fd=%s err=%s', tostring(fd), tostring(err)))
local c1, e1 = core.subscribe(UBUS, 'WiFi.', nil, nil, nil)
local c2, e2 = core.subscribe(UBUS, 'X_PRPLWARE-COM_WiFiController.', nil, nil, nil)
print(string.format('[T2] sub WiFi.(ubus) -> cid=%s err=%s | sub COM-root(ubus) -> cid=%s err=%s', tostring(c1), tostring(e1), tostring(c2), tostring(e2)))
local n = { wifi = 0, com = 0, other = 0 }
local function pump()
  for i = 1, 44 do  -- ~22s
    for _ = 1, 80 do
      local core_id, method, msg = core.next_event()
      if core_id then
        if core_id == c1 then
          n.wifi = n.wifi + 1
          if n.wifi <= 6 or method == 'dm:object-changed' then
            local p1 = (msg and msg.parameters) or {}
            print(string.format('[T2-WIFI] #%d %s path=%s Initialized=%s', n.wifi, tostring(method), tostring(msg and msg.path), tostring(p1.Initialized)))
          end
        elseif core_id == c2 then
          n.com = n.com + 1
          if n.com <= 3 then
            print(string.format('[T2-COM] #%d %s path=%s', n.com, tostring(method), tostring(msg and msg.path)))
          end
        end
      else
        time.sleep(0.01)
      end
    end
    time.sleep(0.5)
  end
end
print('[T2] pumping ~22s (WLD killed by script at t+5s)')
eco.run(pump)
print(string.format('[T2] totals: wifi-events=%d com-events=%d', n.wifi, n.com))
os.exit(0)
'''
stdin, stdout, _ = b.client.exec_command("cat > /tmp/ubus_evt2_test.lua")
stdin.write(t2.encode()); stdin.channel.shutdown_write()
time.sleep(1)
_so, th, _se = b.client.exec_command("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/ubus_evt2_test.lua 2>&1", timeout=120)
time.sleep(5)
wp = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("killing wld eco", wp)
R("kill %s 2>/dev/null" % wp, t=15)
print(th.read().decode(errors="replace"))

print("\n== [3] WLD back? + gl-mesh health ==")
time.sleep(8)
print(R("echo wld-now=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '); tail -2 /var/log/gl-mesh-wld | grep -a initialized; ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=25)[0])
print("guard:", guard())
print("\nDONE-USPAUX (T1: USP err2 after /var/run/usp tree? T2: ubus WiFi. event on respawn?)")
b.close()
