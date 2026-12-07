"""beryl_gl_glmesh_restart.py - Restart gl-mesh exactly once (no duplicate procs), verify initialized.
195 stays L2-blocked. Crash-guarded: re-block if badarg climbs.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def glpids():
    return [p for p in R("ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'", t=20)[0].split() if p.isdigit()]

base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
print("baseline badarg=" + base_badarg + " old-pids=" + ",".join(glpids()))

print("\n== [1] is gl-mesh procd-managed? ==")
print(R("/etc/init.d/gl-mesh enabled 2>&1; echo ---; procd 2>/dev/null; procd_ubus 2>/dev/null; true", t=20)[0])

print("\n== [2] kill old gl-mesh; let procd respawn if managed, else setsid start ==")
old = glpids()
if old:
    print(R("kill " + " ".join(old) + " 2>&1; echo killed", t=20)[0])
time.sleep(6)
new = glpids()
print("after 6s: pids=" + ",".join(new))
if not new:
    print("no procd respawn -> setsid start")
    print(R("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh >/dev/null 2>&1; sleep 1; "
            "ps|grep -a boot_glmesh|grep -av grep", t=30)[0])
    new = glpids()
    print("setsid started: pids=" + ",".join(new))

print("\n== [3] poll gl-mesh status for initialized (x5, 4s apart) ==")
flipped = False
for i in range(5):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"\\|error'", t=25)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

print("\n== [4] gl-mesh WLD-SYNC lines since restart ==")
print(R("grep -a 'WLD-SYNC\\|AMX] connected\\|subscription active\\|on_wld_initialized' /var/log/gl-mesh | tail -12", t=30)[0])

print("\n== [5] full status ==")
print(R("ubus call gl-mesh status 2>&1 | head -50", t=30)[0])

print("\n== [6] get_topology probe (should work now if initialized) ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -30", t=30)[0])

print("\n== [7] crash-guard ==")
new_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
print("badarg now=" + new_badarg + " baseline=" + base_badarg)
if new_badarg != base_badarg:
    print("!! badarg climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=30)[0])

print("\n== [8] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-GLMESH-RESTART flipped=" + str(flipped))
b.close()
