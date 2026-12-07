"""beryl_gl_event2.py - FIXED event-capture: explicit backend load, error-captured subscribes,
WiFi-root property dump (which props have real values?), WLD respawn trigger, both channels.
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
wld = pids("boot_wld"); gl = pids("boot_glmesh")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])
print("wld=" + ",".join(wld) + " gl=" + ",".join(gl))

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
local amx  = require 'gl.mesh.amx'
local eco  = require 'eco'
local t    = require 'eco.time'

-- explicit backend load (both dirs)
for _, d in ipairs({ '/usr/bin/mods/amxb/', '/usr/bin/mods/usp/' }) do
  local l, f = core.load_backend_dir(d)
  print('[B] backend '..d..' loaded='..tostring(l)..' failures='..tostring(f))
end

local n = { ubus = 0, usp = 0, usp_wifi = 0 }
local function mksub(path, which, sink_field)
  local ok, id, err = pcall(amx.subscribe, path, function(method, msg)
    n[sink_field] = n[sink_field] + 1
    print('[EV-' .. which .. '] ' .. tostring(method) .. ' path=' .. tostring(msg and msg.path) ..
          ' params=' .. tostring(msg and msg.parameters and (tostring(msg.parameters.Initialized) or table.concat(msg.parameters, ','))) ..
          ' from=' .. tostring(msg and msg.from) .. ' to=' .. tostring(msg and msg.to))
  end, nil, { event_types = 'dm:object-changed' })
  print('[S] sub ' .. which .. ' ' .. path .. ' ok=' .. tostring(ok) .. ' id=' .. tostring(id) .. ' err=' .. tostring(err))
  return ok
end

eco.run(function()
  -- root read of WiFi (ubus) to see which properties carry values
  local ok, v, e = pcall(amx.get, 'WiFi.', '')
  print('[R] WiFi. root pcall=' .. tostring(ok) .. ' valtype=' .. type(v) .. ' err=' .. tostring(e))
  if type(v) == 'table' then
    for k, vv in pairs(v) do print('[P] WiFi.' .. k .. ' = ' .. tostring(vv)) end
  end

  -- subscribe: COM path on its native channel (ubus), WiFi root on BOTH channels
  mksub('X_PRPLWARE-COM_WiFiController.Network.Device.', 'COM-UBUS', 'ubus')
  local okW, idW, errW = pcall(amx.subscribe, 'WiFi.', function(m, msg)
    n.usp_wifi = n.usp_wifi + 1
    print('[EV-WiFi] ' .. tostring(m) .. ' path=' .. tostring(msg and msg.path) ..
          ' Initialized=' .. tostring(msg and msg.parameters and msg.parameters.Initialized) ..
          ' from=' .. tostring(msg and msg.from) .. ' to=' .. tostring(msg and msg.to))
  end, nil, { event_types = 'dm:object-changed' })
  print('[S] sub WiFi(->usp) ok=' .. tostring(okW) .. ' id=' .. tostring(idW) .. ' err=' .. tostring(errW))

  -- WLD respawn to force the initialized event
  local wp = os.getenv('WLD_PID') or '0'
  print('[I] killing WLD pid=' .. wp .. ' to trigger respawn event')
  os.execute('kill -TERM ' .. wp .. ' 2>/dev/null')
  t.sleep(14)
  print('[R] events: COM-ubus=' .. n.ubus .. ' WiFi-route=' .. n.usp_wifi)
  local ok2, v2, e2 = pcall(function() local r, ee = amx.get('WiFi.', 'Initialized') return r, ee end)
  print('[R] WiFi.Initialized post-respawn pcall=' .. tostring(ok2) .. ' val=[' .. tostring(v2) .. '] err=' .. tostring(e2))
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/event2.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [1] run fixed event-capture (~25s) ==")
print(R("cd /opt/mtkmesh && WLD_PID=" + (wld[0] if wld else "0") +
        " LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' "
        "timeout 30 /usr/bin/eco /tmp/event2.lua 2>&1 | head -50", t=60)[0])

print("\n== [2] WLD back + gl-mesh status ==")
time.sleep(2)
print("wld-now=" + ",".join(pids("boot_wld")))
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0])

print("\n== [3] guard + health ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=" + nb + "; cat /proc/loadavg", t=20)[0])
if nb != "0":
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])
print("\nDONE-EVENT2 (which channel+path actually carries the Initialized change event; which WiFi props have values)")
b.close()
