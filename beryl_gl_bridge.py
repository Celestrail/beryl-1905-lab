"""beryl_gl_bridge.py - WLD-BRIDGE: ODL writable fix + boot_glmesh.lua co-subscription.
 [1] ODL: remove %read-only from Device[].Initialized, set default false
 [2] boot_glmesh.lua: append co-subscribe to WiFi. -> forward Initialized to Device.1.
 [3] restart WLD (supervisor respawns)
 [4] wait WLD DM objects
 [5] kill+start gl-mesh
 [6] poll initialized:true x10
 [7] get_topology
 [8] crash-guard
 [9] guard + health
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

ODL = "/etc/amx/wld/controller.odl"
BOOT = "/opt/mtkmesh/boot_glmesh.lua"

base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
old_gl = pids("boot_glmesh")
old_wld = pids("boot_wld")
print("baseline badarg=" + base_badarg + " gl=" + ",".join(old_gl) + " wld=" + ",".join(old_wld))

# [1] ODL: make Initialized writable (remove %read-only, default false)
print("\n== [1] ODL fix: writable Initialized ==")
print(R("cp " + ODL + " " + ODL + ".bak5; echo backed-odl", t=15)[0])
# sed: replace the line I added earlier
print(R("sed -i 's/    %read-only bool Initialized = true;/    bool Initialized = false;/' " + ODL, t=15)[0])
print("verify:")
print(R("grep -n 'Initialized' " + ODL, t=15)[0])

# [2] boot_glmesh.lua: append co-subscription bridge
print("\n== [2] boot_glmesh.lua: append WLD-BRIDGE ==")
print(R("cp " + BOOT + " " + BOOT + ".bak5; echo backed-boot", t=15)[0])

BRIDGE = r"""
-- WLD-BRIDGE: force a dm:object-changed carrying property 'Initialized' on the path gl-mesh subscribes to.
-- gl-mesh (compiled core) subscribes to X_PRPLWARE-COM_WiFiController.Network.Device and only flips
-- initialized:true when it sees such an event. We set Device.1.Initialized (writable after ODL fix)
-- both reactively (on any WiFi object-changed) and on a timer (so it lands AFTER gl-mesh subscribes).
local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local blog = require 'eco.log'
local et   = require 'eco.time'
local eco  = require 'eco'
local UBUS = 'ubus:/var/run/ubus/ubus.sock'
local P    = 'X_PRPLWARE-COM_WiFiController.Network.Device.1.'
local function force_init(reason)
  local ok, r, e2 = pcall(core.call, UBUS, P, 'Initialized', {true})
  local back, be = pcall(core.call, UBUS, P..'Initialized', 'get', {})
  blog.info('[WLD-BRIDGE] ('..tostring(reason..') set Device.1.Initialized ok='..tostring(ok)..' setRet='..tostring(r)..' readRet='..tostring(back))
end
-- timer: 4 forced sets spread over ~20s to catch gl-mesh's subscription window
eco.run(function()
  for i = 1, 4 do et.sleep(5); force_init('timer'..i) end
end)
-- reactive: also on any WiFi root change
pcall(function()
  local amx = require 'gl.mesh.amx'
  amx.subscribe('WiFi.', function(method)
    if method and method:find('object-changed') then force_init('wld-event') end
  end, nil, { event_types = 'dm:object-changed' })
end)
blog.info('[WLD-BRIDGE] armed (timer x4 + WiFi. co-subscription)')
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat >> " + BOOT, timeout=20)
s.write(BRIDGE.encode()); s.flush(); s.channel.shutdown_write()
time.sleep(1)
print("verify boot_glmesh.lua tail:")
print(R("tail -20 " + BOOT, t=15)[0])

# [3] Restart WLD
print("\n== [3] restart WLD ==")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed-wld", t=15)[0])
time.sleep(10)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld))

# [4] Wait for WLD DM objects
print("\n== [4] wait WLD DM objects ==")
for i in range(8):
    ct = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=15)[0].strip()
    print("  check%d: COM-objects=%s" % (i, ct or "0"))
    if ct and int(ct) > 0:
        break
    time.sleep(4)

# [5] Kill + start gl-mesh
print("\n== [5] restart gl-mesh ==")
cur_gl = pids("boot_glmesh")
if cur_gl:
    print(R("kill " + " ".join(cur_gl) + " 2>&1; echo killed-gl", t=15)[0])
time.sleep(4)
c2 = b.client if b.client else b.connect()
ch, o, e = c2.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(6)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -8", t=15)[0])

# [6] Poll
print("\n== [6] poll status x12 (5s apart) ==")
flipped = False
for i in range(12):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

# [7] get_topology
print("\n== [7] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -50", t=25)[0])

# [8] Log: WLD-BRIDGE + WLD-SYNC lines
print("\n== [8] gl-mesh log: WLD-BRIDGE / WLD-SYNC / init ==")
print(R("grep -a 'WLD-BRIDGE\\|WLD-SYNC\\|on_wld\\|initialized\\|query init\\|dm:object' /var/log/gl-mesh | tail -20", t=25)[0])

# [9] Crash-guard
print("\n== [9] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [10] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-BRIDGE flipped=" + str(flipped) + " gl=" + ",".join(new_gl) + " wld=" + ",".join(new_wld))
b.close()
