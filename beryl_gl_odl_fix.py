"""beryl_gl_odl_fix.py - Add Initialized=true to Device[] in controller.odl, restart WLD + gl-mesh, verify.
195 stays L2-blocked. Crash-guarded. Reversible (.bak4).
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=20)[0]
    return [p for p in out.split() if p.isdigit()]

ODL = "/etc/amx/wld/controller.odl"
base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
old_gl = pids("boot_glmesh")
old_wld = pids("boot_wld")
print("baseline badarg=" + base_badarg + " gl=" + ",".join(old_gl) + " wld=" + ",".join(old_wld))

# [1] Backup + patch ODL via awk (insert Initialized after DeviceNumberOfEntries)
print("\n== [1] backup + patch controller.odl ==")
print(R("cp " + ODL + " " + ODL + ".bak4; echo backed", t=15)[0])
AWK = "awk '/counted with DeviceNumberOfEntries;/{print; print \"    %read-only bool Initialized = true;\"; next} {print}' " + ODL + " > /tmp/ctrl_new.odl && cat /tmp/ctrl_new.odl > " + ODL + " && echo awk-rc=0"
print(R(AWK, t=25)[0])
print("verify Device[] block:")
print(R("grep -n -A4 'object Device' " + ODL, t=15)[0])
print("verify no dup (count of 'Initialized = true' in file):")
print(R("grep -ac 'Initialized = true' " + ODL, t=15)[0])

# [2] Restart WLD (kill eco, supervisor respawns with new ODL after 4s)
print("\n== [2] restart WLD ==")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed-wld", t=15)[0])
time.sleep(10)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld) + ("  (respawned)" if new_wld and new_wld != old_wld else "  (check!)"))

# [3] Wait for WLD to be ready (check ubus objects)
print("\n== [3] wait for WLD DM objects ==")
for i in range(6):
    wifi_ct = R("ubus list 2>/dev/null | grep -ac 'WiFi\\|COM'", t=15)[0].strip()
    print("  check%d: DM-objects=%s" % (i, wifi_ct or "0"))
    if wifi_ct and int(wifi_ct) > 0:
        break
    time.sleep(4)

# [4] Kill + restart gl-mesh
print("\n== [4] restart gl-mesh ==")
cur_gl = pids("boot_glmesh")
if cur_gl:
    print(R("kill " + " ".join(cur_gl) + " 2>&1; echo killed-gl", t=15)[0])
time.sleep(4)
c = b.client if b.client else b.connect()
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(6)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -5", t=15)[0])

# [5] Poll status x10 (5s apart for WLD settle)
print("\n== [5] poll status x10 (5s apart) ==")
flipped = False
for i in range(10):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

# [6] Log
print("\n== [6] gl-mesh WLD-SYNC / init / DM lines (last 20) ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|initialized\\|query\\|dm:object\\|AMX] connected\\|subscription active\\|mesh initialized\\|i1905d' /var/log/gl-mesh | tail -20", t=25)[0])

# [7] get_topology
print("\n== [7] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

# [8] Crash-guard
print("\n== [8] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=25)[0])

# [9] Guard + health
print("\n== [9] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODL-FIX flipped=" + str(flipped) + " gl=" + ",".join(new_gl) + " wld=" + ",".join(new_wld))
b.close()
