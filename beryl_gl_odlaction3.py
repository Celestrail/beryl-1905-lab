"""beryl_gl_odlaction3.py - ODL-native fix: define read_wld_initialized inside wld_definitions.odl's
<!LUA ... !> section (same tag family as addVAPIntf's inline block); remove the boot_wld.lua global.
 [1] restore boot_wld.lua from .bak7
 [2] wld_definitions.odl: keep property block; append standalone <!LUA: ... !> fn at end of file
 [3] restart WLD; verify NO new ODL parse error AND no 'No function implemention found for read_wld'
 [4] standalone GET WiFi.Initialized -> expect true
 [5] restart gl-mesh; poll initialized x10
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

print("\n== [1] restore boot_wld.lua (drop global injection) ==")
print(R("cp " + BOOTW + ".bak7 " + BOOTW + " && echo restored; cat " + BOOTW, t=15)[0])

print("\n== [2] ODL: append standalone <!LUA> function block at end of file ==")
print(R("cp " + WDEF + " " + WDEF + ".bak8; echo backed", t=15)[0])
LUA = "<!LUA:\nfunction read_wld_initialized(object)\n    return true\nend\n!>\n"
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat >> " + WDEF, timeout=15)
s.write(LUA.encode()); s.flush(); s.channel.shutdown_write()
time.sleep(1)
print("full file now:")
print(R("cat " + WDEF, t=15)[0])

print("\n== [3] restart WLD + ODL health (fresh error check) ==")
old_wld = pids("boot_wld")
mark = R("date '+%H:%M:%S'", t=10)[0].strip()
print("restart-mark=" + mark)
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
# fresh errors only (after restart mark time): use sup log tail
print("fresh ODL parse lines (tail of wldsup):")
print(R("tail -12 /var/log/gl-wldsup.log 2>/dev/null", t=15)[0])
print("read_wld resolution warning? (last 3):")
print(R("grep -a 'read_wld' /var/log/gl-wldsup.log 2>/dev/null | tail -3", t=15)[0])

# [4] standalone GET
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
s2, o2, e2 = c.exec_command("cat > /tmp/valchk4.lua", timeout=15)
s2.write(TEST.encode()); s2.flush(); s2.channel.shutdown_write()
print("\n== [4] standalone GET WiFi.Initialized ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk4.lua 2>&1 | head -4", t=30)[0])

# [5] restart gl-mesh + poll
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

# [6] evidence
print("\n== [6] WLD-SYNC + topology + guard ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized\\|AMX] connected' /var/log/gl-mesh | tail -12", t=25)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg=" + nb)
if nb != "0":
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [7] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODLACTION3 flipped=" + str(flipped))
b.close()
