"""beryl_gl_writable_set.py - Decisive: make Initialized Writable, seed the DM store, flip gl-mesh.
 [1] ODL: replace the read-only read-action line with writable 'bool Initialized = true;'
 [2] boot_wld.lua: restore vanilla (.bak7)
 [3] restart WLD; wait COM objects; verify NO new ODL parse errors
 [4] SEED: amx.set('WiFi.','Initialized', true) then read-back (expect true)
 [5] restart gl-mesh; poll initialized x12
 [6] get_topology + WLD-SYNC + crash-guard + guard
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

WDEF = "/etc/amx/wld/wld_definitions.odl"
BOOTW = "/opt/mtkmesh/boot_wld.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] ODL -> writable 'bool Initialized = true;' ==")
print(R("cp " + WDEF + " " + WDEF + ".bak9; echo backed", t=15)[0])
print(R("sed -i 's|.*bool Initialized.*|        bool Initialized = true;|' " + WDEF + " && echo sed-rc=0", t=15)[0])
print("verify ODL Initialized line + tail (drop any leftover <!LUA> block):")
print(R("grep -n 'Initialized' " + WDEF + "; echo ---tail---; tail -4 " + WDEF, t=15)[0])

print("\n== [2] boot_wld.lua -> vanilla (.bak7) ==")
print(R("cp " + BOOTW + ".bak7 " + BOOTW + " 2>/dev/null; echo restored; cat " + BOOTW, t=15)[0])

# [3] restart WLD
print("\n== [3] restart WLD + ODL health ==")
old_wld = pids("boot_wld")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed", t=15)[0])
time.sleep(14)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld))
com_ok = False
for i in range(8):
    ct = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=15)[0].strip()
    print("  check%d: COM=%s" % (i, ct or "0"))
    if ct and int(ct) > 0:
        com_ok = True
        break
    time.sleep(5)
print("fresh ODL parse errors (any 'ERROR' after restart):")
print(R("grep -a 'ERROR\\|syntax error' /var/log/gl-wldsup.log 2>/dev/null | tail -4; echo ---last-sent---; grep -a 'initialized change event sent' /var/log/gl-mesh-wld 2>/dev/null | tail -2", t=20)[0])

# [4] SEED the value
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local core = require 'gl.mesh.amx.core'
local amx  = require 'gl.mesh.amx'
local eco  = require 'eco'
local t    = require 'eco.time'
for _, d in ipairs({ '/usr/bin/mods/amxb/', '/usr/bin/mods/usp/' }) do core.load_backend_dir(d) end
eco.run(function()
  local ok, r, e = pcall(function() local rr, ee = amx.set('WiFi.', 'Initialized', true) return rr, ee end)
  print('[SEED] set WiFi.Initialized=true pcall=' .. tostring(ok) .. ' ret=' .. tostring(r) .. ' err=' .. tostring(e))
  t.sleep(2)
  local a, v, ve = pcall(function() local rr, ee = amx.get('WiFi.', 'Initialized') return rr, ee end)
  print('[SEED] read-back pcall=' .. tostring(a) .. ' valtype=' .. type(v) .. ' VAL=[' .. tostring(v) .. '] err=' .. tostring(ve))
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/seed.lua", timeout=15)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [4] SEED value into WLD DM store ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 15 /usr/bin/eco /tmp/seed.lua 2>&1 | head -6", t=40)[0])

# [5] restart gl-mesh, poll
print("\n== [5] restart gl-mesh + poll x12 ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed-gl", t=15)[0])
time.sleep(4)
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
flipped = False
for i in range(12):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

# [6] evidence
print("\n== [6] WLD-SYNC + get_topology + guard ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized\\|AMX] connected' /var/log/gl-mesh | tail -10", t=25)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg=" + nb)
if nb != "0":
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [7] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-WRITABLESET flipped=" + str(flipped) + " gl=" + ",".join(new_gl) + " wld=" + ",".join(new_wld) + " com_ok=" + str(com_ok))
b.close()
