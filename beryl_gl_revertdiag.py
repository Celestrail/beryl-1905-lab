"""beryl_gl_revertdiag.py - Revert is_wld_path + launcher to clean baseline; run PROPER standalone
value+event diagnostic (eco loop pumped, real round-trips). 195 stays L2-blocked.
 [1] restore amx.lua .bak3 (both copies) -> correct routing WiFi->usp, COM->ubus
 [2] restore boot_glmesh.lua .bak5 (original, no bridge line)
 [3] standalone: amx.get real values + forced-set + event-arrival test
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

A1 = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
BOOT = "/opt/mtkmesh/boot_glmesh.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] revert is_wld_path (restore .bak3 both copies) ==")
print(R("cp " + A1 + ".bak3 " + A1 + " 2>/dev/null; cp " + A2 + ".bak3 " + A2 + " 2>/dev/null; echo reverted; "
        "grep -n 'is_wld_path' " + A1 + " | head -2; sed -n '48,50p' " + A1, t=15)[0])

print("\n== [2] revert launcher (restore .bak5) ==")
print(R("cp " + BOOT + ".bak5 " + BOOT + " 2>/dev/null; echo launcher-reverted; tail -1 " + BOOT, t=15)[0])

# [3] standalone diagnostic (correct routing now)
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx  = require 'gl.mesh.amx'
local eco  = require 'eco'
local time = require 'eco.time'
local function rep(tag, v, e) print('[V] '..tag..' = ' .. tostring(v) .. ' err=' .. tostring(e)) end

local events = {}
local subid
pcall(function()
  subid = amx.subscribe('X_PRPLWARE-COM_WiFiController.Network.Device.', function(method, msg)
    events[#events+1] = method .. ' ' .. tostring(msg and msg.path or '')
  end, nil, { event_types = 'dm:object-changed' })
end)
print('[V] subscribed id='..tostring(subid)..' events-so-far=0')

eco.run(function()
  -- real GETs (eco loop pumps, wait_request resolves)
  local v1,e1 = pcall(amx.get, 'WiFi.', 'Initialized')
  rep('WiFi.Initialized(usp) pcall='..tostring(v1), v1 and pcall() and nil, e1)  -- placeholder
  local a1,v1b,e1b = pcall(function() local r,err=amx.get('WiFi.','Initialized') return r,err end)
  rep('WiFi.Initialized', a1 and v1b or nil, e1b)
  local a2,v2,e2 = pcall(function() local r,err=amx.get('X_PRPLWARE-COM_WiFiController.Network.Device.1.','Initialized') return r,err end)
  rep('Device.1.Initialized(ubus)', a2 and v2 or nil, e2)

  -- forced SETs (try the plausible DM property-set method names)
  local forms = {
    { '_set', { Initialized = true } },
    { 'set',  { Initialized = true } },
    { 'Initialized', { true } },
  }
  for _, f in ipairs(forms) do
    local a3,r3,e3 = pcall(function() local rr,ee=amx.call('X_PRPLWARE-COM_WiFiController.Network.Device.1.', f[1], f[2]) return rr,ee end)
    rep('SET '..f[1], a3 and r3 or nil, e3)
  end

  print('[V] waiting 8s for any dm:object-changed on Device...')
  time.sleep(8)
  print('[V] events-received='..#events)
  for _, ev in ipairs(events) do print('[E]   ' .. ev) end
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/diag3.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()

print("\n== [3] standalone value+event diagnostic (real round-trips, ~15s) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 20 /usr/bin/eco /tmp/diag3.lua 2>&1 | head -40", t=40)[0])

# [4] restart gl-mesh clean (vanilla launcher) so it's in a known state
print("\n== [4] restart gl-mesh with clean (vanilla) launcher ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
print(R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"\\|code'", t=20)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-REVERTDIAG (real values + does a forced SET generate a dm:object-changed gl-mesh can see?)")
b.close()
