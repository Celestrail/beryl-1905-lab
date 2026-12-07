"""beryl_gl_fix2.py - On-device sed patch of is_wld_path (no python on device), verify, restart gl-mesh, poll.
Fresh BerylSSH() to recover from the 10054 drop. 195 stays L2-blocked. Crash-guarded.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()          # fresh connection
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=20)[0]
    return [p for p in out.split() if p.isdigit()]

A1 = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] reconnect state ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
print("gl-pids=" + ",".join(pids("boot_glmesh")))

base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
old_pids = pids("boot_glmesh")

# [1] sed-patch both copies (. stands for the single-quote chars)
print("\n== [1] sed patch + verify ==")
print(R("cp " + A1 + " " + A1 + ".bak3 2>/dev/null; cp " + A2 + " " + A2 + ".bak3 2>/dev/null; echo backed", t=15)[0])
# pattern: return path == 'WiFi' or path:sub(1, 5) == 'WiFi.'   ->  . replaces each '
SED = "s/return path == .WiFi. or path:sub(1, 5) == .WiFi../    return false -- PATCHED route-via-ubus/"
for A in (A1, A2):
    print(R("sed -i '" + SED + "' " + A + " 2>&1; echo sed-rc=$? on " + A, t=20)[0])
print("verify island (lines 48-52):")
print(R("sed -n '48,52p' " + A1, t=15)[0])
print("verify native (lines 48-52):")
print(R("sed -n '48,52p' " + A2, t=15)[0])
print("PATCHED-marker count (should be 2 total):")
print(R("grep -ac 'PATCHED route-via-ubus' " + A1 + " " + A2 + " 2>/dev/null | tr '\\n' ' '", t=15)[0])

# [2] kill old gl-mesh
print("\n== [2] kill old gl-mesh ==")
if old_pids:
    print(R("kill " + " ".join(old_pids) + " 2>&1; echo killed " + ",".join(old_pids), t=15)[0])
time.sleep(4)
print("after-kill=" + ",".join(pids("boot_glmesh")))

# [3] setsid restart (fire-and-close)
print("\n== [3] setsid-start ==")
c = b.client if b.client else b.connect()
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(6)
new_pids = pids("boot_glmesh")
print("new-pids=" + ",".join(new_pids))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -4", t=15)[0])

# [4] poll
print("\n== [4] poll status x10 (4s apart) ==")
flipped = False
for i in range(10):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(4)

# [5] log
print("\n== [5] gl-mesh WLD-SYNC / on_wld lines ==")
print(R("grep -a 'WLD-SYNC\\|on_wld_initialized\\|mesh initialized\\|query init\\|AMX] connected' /var/log/gl-mesh | tail -14", t=25)[0])

# [6] get_topology
print("\n== [6] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

# [7] guard
print("\n== [7] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

print("\n== [8] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-FIX2 flipped=" + str(flipped))
b.close()
