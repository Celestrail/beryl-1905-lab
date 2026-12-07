"""beryl_gl_event3.py - FINAL event capture: default event types (omit event_types, like gl-mesh),
print raw values. Kill WLD to force the initialized event; catch it on COM-ubus and/or WiFi-usp.
gl-mesh left running. 195 stays L2-blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0]
    return [p for p in out.split() if p.isdigit()]

print("== [0] guard ==")
wld = pids("boot_wld")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])
print("wld=" + ",".join(wld))

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
local amx  = require 'gl.mesh.amx'
local eco  = require 'eco'
local t    = require 'eco.time'
for _, d in ipairs({ '/usr/bin/mods/amxb/', '/usr/bin/mods/usp/' }) do
  core.load_backend_dir(d)
end
local function g(obj, rel, tag)
  local ok, v, e = pcall(function() local r, ee = amx.get(obj, rel) return r, ee end)
  print('[G] ' .. tag .. ' pcall=' .. tostring(ok) .. ' type=' .. type(v) .. ' val=[' .. tostring(v) .. '] err=' .. tostring(e))
end
local n = { c = 0 }
eco.run(function()
  g('WiFi.', '', 'WiFi. root')
  g('WiFi.', 'Initialized', 'WiFi.Initialized')
  g('X_PRPLWARE-COM_WiFiController.Network.', '', 'COM Network root')
  local ok1 = pcall(amx.subscribe, 'X_PRPLWARE-COM_WiFiController.Network.Device.', function(m, msg)
    n.c = n.c + 1
    print('[EV-COM] ' .. tostring(m) .. ' path=' .. tostring(msg and msg.path) .. ' Initialized=' ..
      tostring(msg and msg.parameters and msg.parameters.Initialized) .. ' from=' .. tostring(msg and msg.from) .. ' to=' .. tostring(msg and msg.to))
  end)
  print('[S] COM sub ok=' .. tostring(ok1))
  local ok2 = pcall(amx.subscribe, 'WiFi.', function(m, msg)
    n.c = n.c + 1
    print('[EV-WiFi] ' .. tostring(m) .. ' path=' .. tostring(msg and msg.path) .. ' Initialized=' ..
      tostring(msg and msg.parameters and msg.parameters.Initialized) .. ' from=' .. tostring(msg and msg.from) .. ' to=' .. tostring(msg and msg.to))
  end)
  print('[S] WiFi sub ok=' .. tostring(ok2))

  local wp = os.getenv('WLD_PID') or '0'
  print('[I] kill WLD ' .. wp)
  os.execute('kill -TERM ' .. wp .. ' 2>/dev/null')
  t.sleep(16)
  print('[R] events-seen=' .. n.c)
  g('WiFi.', 'Initialized', 'WiFi.Initialized post-respawn')
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/event3.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [1] run (~25s) ==")
print(R("cd /opt/mtkmesh && WLD_PID=" + (wld[0] if wld else "0") +
        " LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' "
        "timeout 30 /usr/bin/eco /tmp/event3.lua 2>&1 | head -45", t=70)[0])

print("\n== [2] WLD back + gl-mesh ==")
time.sleep(2)
print("wld-now=" + ",".join(pids("boot_wld")))
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0])

print("\n== [3] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-EVENT3 (which channel carried the Initialized event; real property values)")
b.close()
