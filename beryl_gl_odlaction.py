"""beryl_gl_odlaction.py - Give WiFi.Initialized a Lua read action (returns true) in wld_definitions.odl.
 [1] snapshot live ODL (.bak7), restore original .bak6, apply property-block sed, prepend <?lua> header
 [2] verify file, restart WLD (supervisor respawn), check ODL parse health
 [3] standalone: amx.get('WiFi.','Initialized') must now return true (careful value dump)
 [4] restart gl-mesh (vanilla launcher; catch-up GET lands on true), poll initialized x10
 [5] get_topology + WLD-SYNC lines + crash-guard + guard + health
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

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] ODL: snapshot -> original -> property block -> lua header ==")
print(R("cp " + WDEF + " " + WDEF + ".bak7; cp " + WDEF + ".bak6 " + WDEF + "; echo restored-original", t=15)[0])
# replace the bare property with a block carrying a read action
print(R("sed -i 's|.*%read-only bool Initialized;.*|bool Initialized {\\n            on action read call read_wld_initialized;\\n        }|' " + WDEF + " && echo sed-property-rc=0", t=15)[0])
# prepend the <?lua ?> function header
print(R("printf '<?lua\\nfunction read_wld_initialized()\\n    return true\\nend\\n?>\\n' > /tmp/luahead.txt && { cat /tmp/luahead.txt; cat " + WDEF + "; } > /tmp/wd_new.odl && cat /tmp/wd_new.odl > " + WDEF + " && echo lua-header-prepended", t=15)[0])
print("verify full file:")
print(R("cat " + WDEF, t=15)[0])

# [2] restart WLD
print("\n== [2] restart WLD + ODL parse health ==")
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
print("ODL errors mentioning wld_definitions/read_wld/Initialized:")
print(R("grep -ai 'wld_definitions\\|read_wld\\|Initialized' /var/log/gl-wldsup.log 2>/dev/null | tail -8; echo ---wldlog---; grep -ai 'error\\|warn' /var/log/gl-mesh-wld 2>/dev/null | grep -ai 'wld_def\\|Initialized' | tail -5", t=20)[0])

# [3] standalone value check (careful dump: separate pcall/val/err)
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
eco.run(function()
  local ok, v, err = pcall(function() local r, ee = amx.get('WiFi.', 'Initialized') return r, ee end)
  print('[V] WiFi.Initialized: pcall=' .. tostring(ok) .. ' valtype=' .. type(v) .. ' VAL=' .. tostring(v) .. ' err=' .. tostring(err))
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/valchk2.lua", timeout=15)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [3] standalone value check ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk2.lua 2>&1 | head -4", t=30)[0])

# [4] restart gl-mesh, poll
print("\n== [4] restart gl-mesh (vanilla launcher) + poll x10 @5s ==")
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

# [5] log + topology + guard
print("\n== [5] gl-mesh WLD-SYNC lines + get_topology ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|mesh initialized\\|query init' /var/log/gl-mesh | tail -10", t=20)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("\nbadarg now=" + nb)
if nb != "0":
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODLACTION flipped=" + str(flipped) + " gl=" + ",".join(new_gl) + " wld=" + ",".join(new_wld))
b.close()
