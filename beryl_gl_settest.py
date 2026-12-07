"""beryl_gl_settest.py - DECISIVE: does amx.set('WiFi.','Initialized',true) persist a readable value?
 [1] set + immediate read-back + delayed read-back (WiFi. via USP channel)
 [2] also try the alternate ODL names (SSIDReady, InitialSSIDSynced) as set targets
 [3] confirm WLD is stable during the test (no restarts of gl-mesh)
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
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0]
    return [p for p in out.split() if p.isdigit()]

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])

TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
local amx  = require 'gl.mesh.amx'
local eco  = require 'eco'
local t    = require 'eco.time'
for _, d in ipairs({ '/usr/bin/mods/amxb/', '/usr/bin/mods/usp/' }) do core.load_backend_dir(d) end
local function rd(tag, obj, rel)
  local ok, v, e = pcall(function() local r, ee = amx.get(obj, rel) return r, ee end)
  print('[G] ' .. tag .. ' pcall=' .. tostring(ok) .. ' type=' .. type(v) .. ' val=[' .. tostring(v) .. '] err=' .. tostring(e))
end
eco.run(function()
  print('--- baseline reads ---')
  rd('WiFi.Initialized', 'WiFi.', 'Initialized')
  rd('WiFi.SSIDReady',   'WiFi.', 'SSIDReady')
  rd('WiFi.InitialSSIDSynced', 'WiFi.', 'InitialSSIDSynced')
  print('--- set WiFi.Initialized=true ---')
  local ok, r, e = pcall(function() local rr, ee = amx.set('WiFi.', 'Initialized', true) return rr, ee end)
  print('[S] set WiFi.Initialized=true pcall=' .. tostring(ok) .. ' ret=' .. tostring(r) .. ' err=' .. tostring(e))
  t.sleep(2)
  rd('WiFi.Initialized post-set', 'WiFi.', 'Initialized')
  t.sleep(3)
  rd('WiFi.Initialized delayed', 'WiFi.', 'Initialized')
  -- does a set on the COM-aliased ubus channel work?
  print('--- set COM Device.1.Initialized (ubus) ---')
  local ok2, r2, e2 = pcall(function() local rr, ee = amx.set('X_PRPLWARE-COM_WiFiController.Network.Device.1.', 'Initialized', true) return rr, ee end)
  print('[S] set COM Dev1.Initialized pcall=' .. tostring(ok2) .. ' ret=' .. tostring(r2) .. ' err=' .. tostring(e2))
  rd('COM Dev1.Initialized post-set', 'X_PRPLWARE-COM_WiFiController.Network.Device.1.', 'Initialized')
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/settest.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [1] set-experiment (~12s) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 20 /usr/bin/eco /tmp/settest.lua 2>&1 | head -30", t=50)[0])

print("\n== [2] gl-mesh status now ==")
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0])

print("\n== [3] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-SETTEST (does a DM-set persist a readable value on WiFi. / COM-Device? -> names the final one-line fix)")
b.close()
