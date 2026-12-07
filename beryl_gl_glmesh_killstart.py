"""beryl_gl_glmesh_killstart.py - Kill gl-mesh by pid, setsid-start fresh, poll initialized:true.
195 stays L2-blocked. Crash-guarded.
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

print("\n== [1] kill old gl-mesh by pid ==")
if old:
    print(R("kill " + " ".join(old) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
print("after-kill pids=" + ",".join(pids("boot_glmesh")))

print("\n== [2] setsid-start fresh gl-mesh ==")
print(R("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1; echo started", t=20)[0])
time.sleep(6)
new = pids("boot_glmesh")
print("new-pids=" + ",".join(new) + ("  (unchanged!)" if new == old and old else "  (fresh)"))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -8", t=15)[0])

print("\n== [3] poll status x6 (4s apart) ==")
flipped = False
for i in range(6):
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|Method not found'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

print("\n== [4] gl-mesh log: USP catch-up lines (last 12) ==")
print(R("grep -a 'AMX] connected\\|WLD-SYNC\\|on_wld_initialized\\|mesh initialized\\|subscription active' /var/log/gl-mesh | tail -12", t=25)[0])

print("\n== [5] get_topology probe ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -30", t=25)[0])

print("\n== [6] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [7] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-KILLSTART flipped=" + str(flipped) + " pids old=" + ",".join(old) + " new=" + ",".join(new))
b.close()
