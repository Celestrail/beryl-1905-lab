"""beryl_gl_fix_ubus_route.py - Patch is_wld_path to route WiFi.* via ubus (already connected).
One-line change in amx.lua (both copies). Kill+restart gl-mesh. Poll initialized:true.
195 stays L2-blocked. Crash-guarded. Reversible (.bak2).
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

A1 = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
old_pids = pids("boot_glmesh")
print("baseline badarg=" + base_badarg + " old-pids=" + ",".join(old_pids))

# [1] Backup + patch
print("\n== [1] backup + patch is_wld_path in both copies ==")
print(R("cp " + A1 + " " + A1 + ".bak3; cp " + A2 + " " + A2 + ".bak3", t=15)[0])

# Use Python on-device for reliable multi-line replacement (no sed escaping issues)
PATCH_PY = r"""
import sys
for f in ["/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua",
          "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"]:
    with open(f, 'r') as fh:
        txt = fh.read()
    old = "    return path == 'WiFi' or path:sub(1, 5) == 'WiFi.'\n"
    new = "    return false -- PATCHED: route all DM reads via ubus (USP not connected in-process)\n"
    if old in txt:
        txt = txt.replace(old, new, 1)
        with open(f, 'w') as fh:
            fh.write(txt)
        print('PATCHED: ' + f)
    else:
        print('NOT FOUND in ' + f + ' (check if already patched)')
        # verify current state
        import subprocess
        r = subprocess.run(['grep','-n','is_wld_path','-A2',f], capture_output=True, text=True)
        print(r.stdout)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/patch_amx.py", timeout=20)
s.write(PATCH_PY.encode()); s.flush(); s.channel.shutdown_write()
print(R("python3 /tmp/patch_amx.py 2>&1 || python /tmp/patch_amx.py 2>&1 || echo 'no python on device, trying eco lua'", t=25)[0])

# Verify the patch
print("verify island copy:")
print(R("grep -n 'is_wld_path\\|return false\\|PATCHED' " + A1 + " | head -6", t=15)[0])
print("verify native copy:")
print(R("grep -n 'is_wld_path\\|return false\\|PATCHED' " + A2 + " | head -6", t=15)[0])

# [2] Kill old gl-mesh
print("\n== [2] kill old gl-mesh ==")
if old_pids:
    print(R("kill " + " ".join(old_pids) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
print("after-kill pids=" + ",".join(pids("boot_glmesh")))

# [3] Setsid-start fresh gl-mesh (fire-and-close)
print("\n== [3] setsid-start gl-mesh ==")
c2 = b.client if b.client else b.connect()
ch, o, e = c2.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3)
ch.close()
time.sleep(6)
new_pids = pids("boot_glmesh")
print("new-pids=" + ",".join(new_pids) + ("  (unchanged!)" if new_pids == old_pids and old_pids else "  (fresh)"))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -5", t=15)[0])

# [4] Poll status x8
print("\n== [4] poll status x8 (4s apart) ==")
flipped = False
for i in range(8):
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|Method not found'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

# [5] Log check
print("\n== [5] gl-mesh log: WLD-SYNC + AMX lines ==")
print(R("grep -a 'WLD-SYNC\\|AMX] connected\\|on_wld_initialized\\|mesh initialized\\|query init\\|query EndPoint' /var/log/gl-mesh | tail -16", t=25)[0])

# [6] get_topology
print("\n== [6] get_topology probe ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

# [7] Crash-guard
print("\n== [7] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

# [8] Guard + health
print("\n== [8] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-FIX flipped=" + str(flipped))
b.close()
