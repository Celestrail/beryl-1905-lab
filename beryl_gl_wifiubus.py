"""beryl_gl_wifiubus.py - standalone decisive test: does the UBUS channel serve WiFi. DM events (Initialized change) when WLD respawns?
 [0] guard
 [1] standalone: connect ubus, subscribe 'WiFi.' (default events), read value, kill WLD eco (sup respawns it), watch for dm:object-changed Initialized ~20s
 [2] gl-mesh health (untouched)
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
local function p(v) print('[U] '..v) end
local l1,f1 = core.load_backend_dir('/usr/bin/mods/amxb/')
local l2,f2 = core.load_backend_dir('/usr/bin/mods/usp/')
p('backends amxb=%s usp=%s' .. '' , nil)
print(string.format('[U] backends amxb=%s(f=%s) usp=%s(f=%s)', tostring(l1),tostring(f1),tostring(l2),tostring(f2)))
local UBUS = 'ubus:/var/run/ubus/ubus.sock'
local fd, err = core.connect(UBUS)
print(string.format('[U] connect ubus fd=%s err=%s', tostring(fd), tostring(err)))
if not fd then os.exit(1) end
-- value reads via ubus
local ok, ret, e3 = pcall(function()
  local id = core.call(UBUS, 'WiFi.', '_get', { rel_path = 'Initialized' })
  return id
end)
print(string.format('[U] get Initialized via ubus -> pcall=%s id=%s', tostring(ok), tostring(ret)))
-- subscribe WiFi. on ubus (default event types, like gl-mesh's COM sub)
local evs = 0
local cid, s1 = core.subscribe(UBUS, 'WiFi.', nil, nil, nil)
print(string.format('[U] subscribe WiFi. ubus -> cid=%s err=%s', tostring(cid), tostring(s1)))
-- pump events for ~22s (WLD kill+respawn happens mid-window)
local t0 = time.seconds()
local changed = 0
local function pump()
  while true do
    local core_id, method, msg = core.next_event()
    if not core_id then
      if time.seconds() - t0 > 22 then return end
      time.sleep(0.2)
    else
      evs = evs + 1
      if method == 'dm:object-changed' and msg and (msg.parameters == nil or true) then
        local p1 = msg.parameters
        local inited = p1 and p1.Initialized
        changed = changed + 1
        print(string.format('[U] EVENT #%d %s path=%s Initialized=%s from=%s to=%s', evs, tostring(method), tostring(msg.path), tostring(inited), tostring(msg['from']), tostring(msg.to)))
      end
    end
  end
end
-- kill WLD eco now (supervisor respawns in ~4s)
local sys = require 'eco.sys'
print('[U] signalling WLD kill from within test (pid via ps)')
-- do the kill from shell instead; test just pumps
eco.run(pump)
'''
stdin, stdout, _ = b.client.exec_command("cat > /tmp/wifi_ubus_test.lua")
stdin.write(test.encode()); stdin.channel.shutdown_write()
time.sleep(1)

wp = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("killing wld eco", wp, "- spawning standalone ubus-WiFi subscriber (22s pump)...")
# start the test in background on the device, kill WLD 3s in (while its sub is live), let sup respawn
_so, th, _se = b.client.exec_command("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/wifi_ubus_test.lua 2>&1", timeout=60)
time.sleep(6)  # let it connect + subscribe
R("kill %s 2>/dev/null; echo wld-killed" % wp, t=15)
out = th.read().decode(errors="replace")
print(out)

print("\n== [2] WLD back + gl-mesh untouched ==")
print(R("echo wld-now=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '); ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=25)[0])
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])
print("\nDONE-WIFIUBUS (ubus WiFi. sub: value? events on respawn? -> decides the one-line route patch)")
b.close()
