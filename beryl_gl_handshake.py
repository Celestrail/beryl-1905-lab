"""beryl_gl_handshake.py - the moment of truth.
 [1] new gl-mesh (24958) log: did it create subscription 2 / WiFi sub / run start_wld or see 'wld' running?
 [2] handshake: kill WLD eco pid -> run-wld.sh respawn -> WLD boot-time Initialized event -> gl-mesh WiFi sub catches -> flip
 [3] poll status; if not flipped, dump subscription/WLD-SYNC lines for next step
 [4] crash-guard: re-block 195 if badarg grew
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def guard():
    return R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0]

print("== [0] guard + pids ==")
print(guard())
print(R("ps|grep -aE 'run-(wld|i1905d|glmesh|amxrt)|boot_(wld|i1905d|glmesh)|island/usr/bin/amxrt'|grep -av awk|grep -av grep", t=25)[0])

print("\n== [1] new gl-mesh log: subscription 2 / WiFi / start_wld? ==")
print(R("grep -aE 'create subscription|path WiFi|start_wld|start_proc' /var/log/gl-mesh | tail -4; echo ---last12---; grep -a 'gl-mesh[' /var/log/gl-mesh | tail -12", t=25)[0])

print("\n== [2] handshake: kill WLD eco -> respawn -> Initialized event ==")
wp = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("killing wld eco", wp)
R("kill %s 2>/dev/null" % wp, t=10)
time.sleep(4)
wp2 = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("wld eco now:", wp2, "(respawned)" if wp2 and wp2 != wp else "(!)")
flipped = False
for i in range(12):
    time.sleep(5)
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if '"initialized": true' in st:
        flipped = True
        break

print("\n== [3] post-handshake log (subscription / WLD-SYNC / on_wld) ==")
print(R("grep -aE 'create subscription|WLD-SYNC|on_wld|query|Initialized' /var/log/gl-mesh | tail -15", t=20)[0])

if not flipped:
    print("\n== [3b] full new-gl-mesh section (since handshake) ==")
    print(R("awk '/got SIGTERM|Got SIGTERM|mesh_core.lua:871/{n=NR} END{print n}' /var/log/gl-mesh; echo ---last-20---; tail -20 /var/log/gl-mesh", t=25)[0])

print("\n== [4] verification ==")
if flipped:
    print(R("ubus call gl-mesh get_topology 2>&1 | head -30", t=30)[0])
    print(R("ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|remain|code'", t=20)[0])
bad = guard()
if "195-blocked=0" in bad:
    print("!! 195 UNBLOCKED - RE-BLOCKING (crash guard)")
    R("nft -f /tmp/gl_195block.nft 2>&1", t=20)
print("guard:", guard())
print("\nDONE-HANDSHAKE flipped=%s" % flipped)
b.close()
