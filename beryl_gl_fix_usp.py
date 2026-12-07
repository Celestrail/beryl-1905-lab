"""beryl_gl_fix_usp.py - Patch amx.lua is_wld_path to route WiFi.* via ubus (already connected),
restart gl-mesh, verify initialized:true. 195 stays L2-blocked. Reversible (.bak).
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    return [p for p in R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()]

A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("baseline badarg=" + base_badarg + " pids=" + ",".join(pids("boot_glmesh")))

print("\n== [1] backup + patch is_wld_path in BOTH copies ==")
# backup
print(R("cp " + A + " " + A + ".bak2; cp " + A2 + " " + A2 + ".bak2", t=15)[0])
# patch: replace the body of is_wld_path to always return false (force ubus)
PATCH = r"""#!/bin/sh
# Patch is_wld_path in amx.lua to force ubus routing (WLD serves both channels)
for f in /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua /usr/local/lib/lua/5.4/gl/mesh/amx.lua; do
  sed -i 's|return path == .WiFi. or path:sub(1, 5) == .WiFi..|return false -- patched: force ubus|' "$f"
done
echo '--- verify ---'
grep -n 'is_wld_path\\|return false' /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua | head -6
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/patch_amx.sh", timeout=20)
s.write(PATCH.encode()); s.flush(); s.channel.shutdown_write()
print(R("sh /tmp/patch_amx.sh 2>&1", t=25)[0])

print("\n== [2] kill old gl-mesh ==")
old = pids("boot_glmesh")
if old:
    print(R("kill " + " ".join(old) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
print("after-kill pids=" + ",".join(pids("boot_glmesh")))

print("\n== [3] setsid-start fresh gl-mesh (fire-and-close) ==")
c = b.client if b.client else b.connect()
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(4)
ch.close()
time.sleep(6)
new = pids("boot_glmesh")
print("new-pids=" + ",".join(new))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -5", t=15)[0])

print("\n== [4] poll status x8 (4s apart) ==")
flipped = False
for i in range(8):
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|Method not found'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

print("\n== [5] gl-mesh log: AMX connect lines (should now show ubus for WiFi reads) ==")
print(R("grep -a 'AMX] connected\\|WLD-SYNC\\|on_wld_initialized\\|mesh initialized\\|subscription active\\|query initialized\\|query EndPoint' /var/log/gl-mesh | tail -16", t=25)[0])

print("\n== [6] get_topology probe ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -30", t=25)[0])

print("\n== [7] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [8] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-FIX-USP flipped=" + str(flipped))
b.close()
