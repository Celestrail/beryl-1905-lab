"""beryl_gl_bridge2.py - Fix broken launcher, clean wld_bridge.lua, syntax-check, restart gl-mesh, poll.
195 stays L2-blocked. Crash-guarded. All reversible (.bak5 backups exist).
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

BOOT = "/opt/mtkmesh/boot_glmesh.lua"
BRG = "/opt/mtkmesh/wld_bridge.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] restore launcher from .bak5 ==")
print(R("cat " + BOOT + ".bak5 > " + BOOT + " && echo restored; cat " + BOOT, t=15)[0])

print("\n== [2] write clean wld_bridge.lua ==")
BRIDGE = r"""local core = require 'gl.mesh.amx.core'
core.load_backend_dir('/usr/bin/mods/amxb/')
core.load_backend_dir('/usr/bin/mods/usp/')
local blog = require 'eco.log'
local et = require 'eco.time'
local eco = require 'eco'
local amx = require 'gl.mesh.amx'
local UBUS = 'ubus:/var/run/ubus/ubus.sock'
local P = 'X_PRPLWARE-COM_WiFiController.Network.Device.1.'
local function live_val()
  local a, v, verr = pcall(amx.call, 'WiFi.', 'Initialized', {})
  return v, verr
end
local function force_init(tag)
  local ok = pcall(core.call, UBUS, P, 'Initialized', {true})
  local a, v, verr = pcall(amx.call, P .. 'Initialized', 'get', {})
  local w, werr = live_val()
  blog.info('[WLD-BRIDGE] ' .. tag .. ' set_ok=' .. tostring(ok) .. ' dev_read=' .. tostring(v) .. ' wifi_live=' .. tostring(w) .. ' wifi_err=' .. tostring(werr))
end
eco.run(function()
  for i = 1, 4 do
    et.sleep(5)
    force_init('timer' .. i)
  end
end)
pcall(function()
  amx.subscribe('WiFi.', function(method)
    if method:find('object-changed') then
      force_init('wld-event')
    end
  end, nil, { event_types = 'dm:object-changed' })
end)
blog.info('[WLD-BRIDGE] armed')
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > " + BRG, timeout=20)
s.write(BRIDGE.encode()); s.flush(); s.channel.shutdown_write()
time.sleep(1)
print(R("wc -c " + BRG, t=10)[0])

print("\n== [3] append one dofile line to launcher ==")
s2, o2, e2 = c.exec_command("echo \"dofile('" + BRG + "')\" >> " + BOOT, timeout=15)
o2.read(); s2.close()
time.sleep(1)
print(R("cat " + BOOT, t=10)[0])

print("\n== [4] syntax-check both files (loadfile, no exec) ==")
CHK = "local f, err = loadfile('" + BRG + "'); print('SYNCHK-bridge ok=' .. tostring(f ~= nil) .. ' err=' .. tostring(err)); "
CHK += "f = loadfile('" + BOOT + "'); print('SYNCHK-boot ok=' .. tostring(f ~= nil) .. ' err=' .. tostring(err)); os.exit(0)"
s3, o3, e3 = c.exec_command("cat > /tmp/synchk.lua", timeout=15)
s3.write(CHK.encode()); s3.flush(); s3.channel.shutdown_write()
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/synchk.lua 2>&1", t=30)[0])

print("\n== [5] start gl-mesh (fire-and-close) ==")
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -6", t=15)[0])

print("\n== [6] poll x14 @5s (timers fire at 5/10/15/20s) ==")
flipped = False
for i in range(14):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

print("\n== [7] WLD-BRIDGE log lines ==")
print(R("grep -a 'WLD-BRIDGE\\|WLD-SYNC\\|on_wld\\|initialized' /var/log/gl-mesh | tail -20", t=25)[0])

print("\n== [8] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

print("\n== [9] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb)
if nb != "0":
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [10] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-BRIDGE2 flipped=" + str(flipped))
b.close()
