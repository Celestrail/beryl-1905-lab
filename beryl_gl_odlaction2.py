"""beryl_gl_odlaction2.py - Clean ODL read-action: function in boot_wld.lua, ODL property block.
 [1] revert wld_definitions.odl to original .bak6, apply property-block sed (NO <?lua> header)
 [2] backup + patch boot_wld.lua: inject read_wld_initialized global before dofile
 [3] restart WLD (supervisor respawn), check ODL parse health
 [4] standalone value check: amx.get('WiFi.','Initialized') == true?
 [5] restart gl-mesh, poll initialized x10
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

# [1] Revert ODL to original, apply property-block sed (no <?lua> header)
print("\n== [1] ODL: revert + property block ==")
print(R("cp " + WDEF + ".bak6 " + WDEF + " && echo reverted-to-original", t=15)[0])
# sed: replace '%read-only bool Initialized;' with the block
# Use a two-step: first mark the line, then use sed range
print(R("sed -i 's/%read-only bool Initialized;/%read-only bool Initialized { on action read call read_wld_initialized; }/' " + WDEF + " && echo sed-rc=0", t=15)[0])
print("verify:")
print(R("grep -n 'Initialized' " + WDEF, t=15)[0])

# [2] Patch boot_wld.lua: inject the function before the dofile
print("\n== [2] boot_wld.lua: inject read_wld_initialized ==")
print(R("cp " + BOOTW + " " + BOOTW + ".bak7; echo backed", t=15)[0])
# The current boot_wld.lua is a single-line package.path + dofile.
# I'll create a clean two-line version:
NEW_BOOTW = (
    'read_wld_initialized=function() return true end\n'
    'package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..package.path; '
    'package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..package.cpath; '
    'local ok,e=pcall(dofile,"/etc/amx/wld/wld.lua")\n'
    'print("[WLD] dofile:",ok,(not ok and ("ERR:"..tostring(e):sub(1,300))) or "")\n'
)
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > " + BOOTW, timeout=15)
s.write(NEW_BOOTW.encode()); s.flush(); s.channel.shutdown_write()
time.sleep(1)
print("new boot_wld.lua:")
print(R("cat " + BOOTW, t=15)[0])

# [3] Restart WLD
print("\n== [3] restart WLD + ODL health ==")
old_wld = pids("boot_wld")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed", t=15)[0])
time.sleep(14)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld))
for i in range(8):
    ct = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=15)[0].strip()
    print("  check%d: COM=%s" % (i, ct or "0"))
    if ct and int(ct) > 0:
        break
    time.sleep(5)
print("ODL parse errors:")
print(R("grep -ai 'ERROR\\|syntax\\|read_wld\\|Initialized' /var/log/gl-wldsup.log 2>/dev/null | tail -8", t=20)[0])

# [4] Standalone value check
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
eco.run(function()
  local ok, v, err = pcall(function() local r, ee = amx.get('WiFi.', 'Initialized') return r, ee end)
  print('[V] WiFi.Initialized pcall=' .. tostring(ok) .. ' valtype=' .. type(v) .. ' VAL=' .. tostring(v) .. ' err=' .. tostring(err))
  os.exit(0)
end)
"""
s2, o2, e2 = c.exec_command("cat > /tmp/valchk3.lua", timeout=15)
s2.write(TEST.encode()); s2.flush(); s2.channel.shutdown_write()
print("\n== [4] standalone value check ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk3.lua 2>&1 | head -4", t=30)[0])

# [5] Restart gl-mesh, poll
print("\n== [5] restart gl-mesh + poll x10 ==")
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
for i in range(10):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

# [6] Log + topology + guard
print("\n== [6] WLD-SYNC + get_topology + crash-guard ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized\\|AMX] connected' /var/log/gl-mesh | tail -14", t=25)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg=" + nb)
if nb != "0":
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [7] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODLACTION2 flipped=" + str(flipped))
b.close()
