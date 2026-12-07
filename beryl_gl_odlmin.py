"""beryl_gl_odlmin.py - MINIMAL fix: give WiFi.Initialized a real DM-store value.
 [1] wld_definitions.odl: '%read-only bool Initialized;' -> 'bool Initialized = true;'
     (read-only with no Lua getter = DM store serves empty -> gl-mesh catch-up GET fails;
      writable+default = store has a value; WLD's runtime set still works)
 [2] revert controller.odl to .bak4 (drop my Device[] additions - not needed for the GET path)
 [3] restart WLD (supervisor respawns with new ODL), wait for COM objects
 [4] standalone verify amx.get('WiFi.','Initialized') now returns a real value
 [5] restart gl-mesh (vanilla launcher; on_active -> query_initialized 'current' -> GET true)
 [6] poll initialized / get_topology / crash-guard / guard + health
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
CTRL = "/etc/amx/wld/controller.odl"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] patch wld_definitions.odl (backup .bak6) ==")
print(R("grep -n 'Initialized' " + WDEF, t=15)[0])
print(R("cp " + WDEF + " " + WDEF + ".bak6; sed -i 's/%read-only bool Initialized;/bool Initialized = true;/' " + WDEF + "; echo sed-rc=$?; grep -n 'Initialized' " + WDEF, t=15)[0])

print("\n== [2] revert controller.odl to .bak4 ==")
print(R("cp " + CTRL + ".bak4 " + CTRL + " 2>/dev/null && echo reverted; grep -ac 'Initialized' " + CTRL, t=15)[0])

print("\n== [3] restart WLD ==")
old_wld = pids("boot_wld")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed-wld", t=15)[0])
time.sleep(12)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld))
for i in range(6):
    ct = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=15)[0].strip()
    print("  check%d: COM-objects=%s" % (i, ct or "0"))
    if ct and int(ct) > 0:
        break
    time.sleep(5)

# [4] standalone value check (eco loop pumped, real round-trip)
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
eco.run(function()
  local a, v, e = pcall(function() local r, ee = amx.get('WiFi.', 'Initialized') return r, ee end)
  print('[V] WiFi.Initialized pcall=' .. tostring(a) .. ' val=' .. tostring(v) .. ' err=' .. tostring(e))
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/valchk.lua", timeout=15)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [4] standalone value check ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk.lua 2>&1 | head -6", t=30)[0])

# [5] restart gl-mesh with vanilla launcher
print("\n== [5] restart gl-mesh (vanilla launcher) ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))

# [6] poll
print("\n== [6] poll x8 @5s ==")
flipped = False
for i in range(8):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

print("\n== [7] gl-mesh WLD-SYNC / init lines ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|mesh initialized\\|query' /var/log/gl-mesh | tail -12", t=25)[0])

print("\n== [8] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

print("\n== [9] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb)
if nb != "0":
    print("!! climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [10] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODL-MIN flipped=" + str(flipped) + " gl=" + ",".join(new_gl) + " wld=" + ",".join(new_wld))
b.close()
