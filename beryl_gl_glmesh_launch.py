"""beryl_gl_glmesh_launch.py - Resilient gl-mesh start: fire-and-close (no blocking EOF read).
If already running (from the hung call) just poll. 195 stays L2-blocked. Crash-guarded.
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
print("baseline badarg=" + base_badarg + " pids-now=" + ",".join(pids("boot_glmesh")))

# [1] if none running, fire-and-close the launch (do NOT read EOF; use exec_command + close)
if not pids("boot_glmesh"):
    c = b.client if b.client else b.connect()
    ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
    # issue, then close immediately; do not block on o.read()
    time.sleep(3)
    ch.close()
    print("[1] launched (fire-and-close). pids now=" + ",".join(pids("boot_glmesh")))
else:
    print("[1] gl-mesh already running, skip launch.")

print("\n== [2] poll status x8 (4s apart) ==")
flipped = False
for i in range(8):
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|Method not found'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

print("\n== [3] gl-mesh log: USP catch-up (last 12) ==")
print(R("grep -a 'AMX] connected\\|WLD-SYNC\\|on_wld_initialized\\|mesh initialized\\|subscription active' /var/log/gl-mesh | tail -12", t=25)[0])

print("\n== [4] get_topology probe ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -30", t=25)[0])

print("\n== [5] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-LAUNCH flipped=" + str(flipped))
b.close()
