"""beryl_gl_glmesh_restart2.py - Restart gl-mesh via init.d (procd), verify initialized:true.
Non-blocking. 195 stays L2-blocked. Crash-guarded.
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

base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
old = pids("boot_glmesh")
print("baseline badarg=" + base_badarg + " old-pids=" + ",".join(old))

print("\n== [1] /etc/init.d/gl-mesh restart (procd, non-blocking) ==")
print(R("/etc/init.d/gl-mesh restart; echo rc=$?", t=30)[0])
time.sleep(6)
new = pids("boot_glmesh")
print("new-pids=" + ",".join(new) + ("  (unchanged?!)" if new == old else "  (respawned)"))
if not new:
    print("no pid yet -> wait more")
    time.sleep(8)
    new = pids("boot_glmesh")
    print("new-pids=" + ",".join(new))

print("\n== [2] poll gl-mesh status x5 ==")
flipped = False
for i in range(5):
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|error'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

print("\n== [3] gl-mesh log: WLD-SYNC catch-up ==")
print(R("grep -a 'WLD-SYNC\\|AMX] connected\\|subscription active\\|on_wld_initialized\\|mesh initialized' /var/log/gl-mesh | tail -14", t=25)[0])

print("\n== [4] full status ==")
print(R("ubus call gl-mesh status 2>&1 | head -60", t=25)[0])

print("\n== [5] get_topology probe ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

print("\n== [6] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [7] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-GLMESH-RESTART2 flipped=" + str(flipped))
b.close()
