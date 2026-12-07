"""beryl_gl_eventtest.py - DECISIVE on-device event capture. gl-mesh left running.
Subscribes a fresh standalone eco process to dm:object-changed on BOTH the USP 'WiFi.' path and
the ubus COM path; reads Initialized via each channel; then KILLS WLD so the supervisor respawns it
and fires its '[WLD-SYNC] initialized change event' -> we see which channel/path carries that event.
195 stays L2-blocked. Re-blocks if badarg climbs.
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

print("== [0] guard + wld pid to kill later ==")
base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
wld = pids("boot_wld")
print("baseline badarg=" + base_badarg + " wld=" + ",".join(wld) + " gl=" + ",".join(pids("boot_glmesh")))

# Standalone subscriber that captures events on BOTH channels, then triggers WLD respawn
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
local t   = require 'eco.time'

local function rd(obj, rel, tag)
  local a, v, e = pcall(function() local r, ee = amx.get(obj, rel) return r, ee end)
  print('[R] ' .. tag .. ' pcall=' .. tostring(a) .. ' val=[' .. tostring(v) .. '] err=' .. tostring(e))
end
local n = { usp = 0, ubus = 0 }
-- USP channel (WiFi. root)
local a1 = pcall(amx.subscribe, 'WiFi.', function(method, msg)
  n.usp = n.usp + 1
  print('[E-USP] ' .. tostring(method) .. ' path=' .. tostring(msg and msg.path) .. ' props=' ..
        (msg and msg.parameters and (tostring(msg.parameters.Initialized) or '?') or '?'))
end, nil, { event_types = 'dm:object-changed' })
print('[S] sub USP WiFi. -> ' .. tostring(a1))
-- UBUS channel (COM alias)
local a2 = pcall(amx.subscribe, 'X_PRPLWARE-COM_WiFiController.Network.Device.', function(method, msg)
  n.ubus = n.ubus + 1
  print('[E-UBUS] ' .. tostring(method) .. ' path=' .. tostring(msg and msg.path) .. ' props=' ..
        (msg and msg.parameters and (tostring(msg.parameters.Initialized) or '?') or '?'))
end, nil, { event_types = 'dm:object-changed' })
print('[S] sub UBUS COM -> ' .. tostring(a2))

eco.run(function()
  rd('WiFi.', 'Initialized', 'USP WiFi.Initialized')
  rd('X_PRPLWARE-COM_WiFiController.Network.Device.', 'Initialized', 'UBUS COM-Dev.Initialized')
  rd('X_PRPLWARE-COM_WiFiController.Network.', 'SSIDReady', 'UBUS Network.SSIDReady')
  print('[I] now signalling WLD respawn (SIGTERM to its eco pid from env)')
  os.execute('kill -TERM ' .. os.getenv('WLD_PID') .. ' 2>/dev/null')
  print('[I] waiting 12s for WLD respawn + initialized event...')
  t.sleep(12)
  print('[R] events usp=' .. n.usp .. ' ubus=' .. n.ubus)
  rd('WiFi.', 'Initialized', 'USP WiFi.Initialized (post-respawn)')
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/event_test.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [1] run event-capture (WLD respawn triggers Initialized event, ~20s) ==")
print(R("cd /opt/mtkmesh && WLD_PID=" + (wld[0] if wld else "0") +
        " LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' "
        "timeout 25 /usr/bin/eco /tmp/event_test.lua 2>&1 | head -40", t=60)[0])

print("\n== [2] WLD back up? ==")
time.sleep(3)
print("wld-now=" + ",".join(pids("boot_wld")))

print("\n== [3] gl-mesh status (did the running gl-mesh catch it?) ==")
print(R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0])
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized' /var/log/gl-mesh | tail -8", t=20)[0])

print("\n== [4] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [5] guard + health ==")
print(R("echo wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-EVENTTEST (which channel/path carries the Initialized change event + does a value exist?)")
b.close()
