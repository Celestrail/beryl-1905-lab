"""beryl_gl_diag2.py - READ-ONLY-ish standalone value+event proof (gl-mesh stays up, no gl-mesh restart).
 [1] ODL state of Device-root Initialized
 [2] standalone eco test (loop pumped):
     A. amx.get('WiFi.','Initialized')            [USP] real value
     B. amx.get(COM...Network.Device., 'Initialized') [UBUS] real value (default false?)
     C. subscribe to gl-mesh's EXACT path (UBUS, dm:object-changed) + also to WiFi. (USP)
     D. try SET forms on the COM Device root: ('_set',{Initialized=true}), ('Initialized',{true})
        then read-back B; wait 5s; log any events seen
     E. WLD restart test NOT done here (keep gl-mesh alive) - deferred
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] ODL Device-root Initialized line ==")
print(R("grep -n 'Initialized' /etc/amx/wld/controller.odl", t=15)[0])

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
local t   = require 'eco.time'
local P   = 'X_PRPLWARE-COM_WiFiController.Network.Device.'

local ev_usp, ev_ubus = 0, 0
local function mksub(path, sink, n)
  local a, id = pcall(amx.subscribe, path, function(method, msg)
    sink[sink.n+1] = method .. ' path=' .. tostring(msg and msg.path or '') .. ' prop=' .. tostring(msg and msg.parameters and (msg.parameters.Initialized and 'Initialized' or '?'))
    n[kind] = n[kind] + 1
  end, nil, { event_types = 'dm:object-changed' })
  return id
end
local sink = { n = 0 }
local kind = 'ubus'
local idU = pcall(amx.subscribe, P, function(m, msg)
  ev_ubus = ev_ubus + 1
  print('[EV-UBUS] ' .. tostring(m) .. ' ' .. tostring(msg and msg.path or '') .. ' params=' .. tostring(msg and msg.parameters or ''))
end, nil, { event_types = 'dm:object-changed' })
print('[D] sub UBUS '..P..' -> '..tostring(idU))
kind = 'usp'
local idW = pcall(amx.subscribe, 'WiFi.', function(m, msg)
  ev_usp = ev_usp + 1
  print('[EV-USP] ' .. tostring(m) .. ' ' .. tostring(msg and msg.path or '') .. ' params=' .. tostring(msg and msg.parameters or ''))
end, nil, { event_types = 'dm:object-changed' })
print('[D] sub USP WiFi. -> '..tostring(idW))

local function gt(obj, rel, tag)
  local a, v, e = pcall(function() local r, ee = amx.get(obj, rel) return r, ee end)
  print('[D] '..tag..': pcall='..tostring(a)..' val='..tostring(v)..' err='..tostring(e))
end

eco.run(function()
  print('--- values ---')
  gt('WiFi.', 'Initialized', 'A WiFi.Initialized(USP)')
  gt(P, 'Initialized', 'B COM Device-root.Initialized(UBUS)')

  print('--- SET forms on COM Device root ---')
  local s1, r1, e1 = pcall(function() local rr, ee = amx.call(P, '_set', { Initialized = true }) return rr, ee end)
  print('[D] SET _set{Initialized=true}: pcall='..tostring(s1)..' ret='..tostring(r1)..' err='..tostring(e1))
  local s2, r2, e2 = pcall(function() local rr, ee = amx.call(P, 'Initialized', { true }) return rr, ee end)
  print('[D] SET Initialized{true}: pcall='..tostring(s2)..' ret='..tostring(r2)..' err='..tostring(e2))
  gt(P, 'Initialized', 'B2 read-back after sets')
  gt('WiFi.', 'Initialized', 'A2 WiFi.Initialized after')

  print('--- wait 6s for events ---')
  t.sleep(6)
  print('[EV] ubus-events='..ev_ubus..' usp-events='..ev_usp)
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/diag2.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [2] standalone proof (real round-trips, ~15s) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 20 /usr/bin/eco /tmp/diag2.lua 2>&1 | head -50", t=50)[0])

print("\n== [3] guard + gl-mesh health (must be untouched) ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=25)[0])
print("\nDONE-DIAG2 (A: is the real value served? B: writable root property? E: does a set generate a dm:object-changed gl-mesh can see?)")
b.close()
