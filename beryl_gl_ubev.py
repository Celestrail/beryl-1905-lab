"""beryl_gl_ubev.py - DECISIVE ubus WiFi. event test (proper window).
Subscribe WiFi. on ubus with event_types=1 (gl-mesh's exact shape) AND default,
kill WLD eco WITH pump running, wait through the full respawn (~4-10s),
count dm:object-changed Initialized events on ubus. WLD confirmed up first.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard + pre-state ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
wp = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
com = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=20)[0].strip()
print("wld eco:", wp, "COM=%s" % com)
if not wp or com == "0":
    print("WLD not ready - aborting (bring it up first)")
    sys.exit(0)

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
print(string.format('[B] connect ubus fd=%s err=%s', tostring(fd), tostring(err)))
if not fd then os.exit(1) end
-- two subs: (a) gl-mesh's exact shape et=1; (b) default
local c1, e1 = core.subscribe(UBUS, 'WiFi.', nil, 1, nil)
local c2, e2 = core.subscribe(UBUS, 'WiFi.', nil, nil, nil)
print(string.format('[B] sub1 et=1 -> cid=%s err=%s | sub2 default -> cid=%s err=%s', tostring(c1), tostring(e1), tostring(c2), tostring(e2)))
local ev1, ev2 = 0, 0
local function pump()
  for i = 1, 36 do  -- ~24s
    for _ = 1, 80 do
      local core_id, method, msg = core.next_event()
      if core_id then
        if core_id == c1 then ev1 = ev1 + 1
        elseif core_id == c2 then ev2 = ev2 + 1 end
        if method == 'dm:object-changed' or (ev1 + ev2) <= 6 then
          local p1 = (msg and msg.parameters) or {}
          print(string.format('[B] cid=%s %s path=%s Initialized=%s', tostring(core_id), tostring(method), tostring(msg and msg.path), tostring(p1.Initialized)))
        end
      else
        time.sleep(0.01)
      end
    end
    time.sleep(0.5)
  end
end
print('[B] pumping ~24s; kill WLD now')
eco.run(pump)
print(string.format('[B] total: sub1(et=1)=%d sub2(default)=%d', ev1, ev2))
os.exit(0)
'''
stdin, stdout, _ = b.client.exec_command("cat > /tmp/ubus_evt_test.lua")
stdin.write(test.encode()); stdin.channel.shutdown_write()
time.sleep(1)

_so, th, _se = b.client.exec_command("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/ubus_evt_test.lua 2>&1", timeout=90)
time.sleep(4)   # let both subs activate
wp2 = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("killing wld eco", wp2, "(mid-pump); supervisor respawns it in ~4s")
R("kill %s 2>/dev/null" % wp2, t=15)
out = th.read().decode(errors="replace")
print(out)

print("\n== [3] WLD back + gl-mesh health ==")
print(R("echo wld-now=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '); ubus call gl-mesh status 2>&1 | grep -a 'initialized'; echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
print("\nDONE-UBEV (ubus WiFi. delivers Initialized change? et=1 or default? -> the route patch is nameable)")
b.close()
