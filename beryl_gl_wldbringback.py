"""beryl_gl_wldbringback.py - check WLD state, bring it back up cleanly (via procd instance), verify + health."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard + procs ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
print(R("ps|grep -aE 'run-wld|boot_wld'|grep -av grep", t=20)[0])

print("\n== [1] wld procd instance state ==")
print(R("ubus call service list 2>/dev/null | awk '/\"gl-mesh\"/{f=1} f&&/\"wld\"/{w=1} w{print} w&&/^\\t\\t\\t\\},?$/{exit}'", t=25)[0])

print("\n== [2] wldsup log tail (what happened to eco?) ==")
print(R("tail -8 /var/log/gl-wldsup.log 2>/dev/null; echo ---; tail -5 /var/log/gl-mesh-wld 2>/dev/null", t=20)[0])

print("\n== [3] if wld eco down -> restart the procd instance (stop+start gl-mesh service is heavy; just nuke loop+respawn) ==")
ecopid = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=15)[0].strip()
loop = R("ps|grep -a 'run-wld.sh'|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=15)[0].strip()
print("wld eco pids: %r run-wld loop: %r" % (ecopid, loop))
if not ecopid:
    if loop:
        print("loop alive, no eco -> loop stuck? restart loop instance via service")
        print(R("/etc/init.d/gl-mesh stop 2>&1 | head -2; sleep 2; /etc/init.d/gl-mesh start 2>&1 | head -2; echo restarted", t=40)[0])
    else:
        print("no loop, no eco -> restart service")
        print(R("/etc/init.d/gl-mesh start 2>&1 | head -3; echo started", t=30)[0])
    time.sleep(12)
    ecopid = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=15)[0].strip()
    print("wld eco now:", ecopid)

print("\n== [4] wait WLD DM objects + verify WLD log initialized event ==")
for i in range(4):
    time.sleep(8)
    com = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=20)[0].strip()
    inited = R("tail -3 /var/log/gl-mesh-wld 2>/dev/null | grep -a 'initialized' | tail -1", t=20)[0].strip()
    print("  t+%ds COM=%s wld-init-log=%r" % ((i+1)*8, com, inited))
    if com and com != '0':
        break

print("\n== [5] gl-mesh status + USP reconnect lines ==")
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0])
print(R("tail -6 /var/log/gl-mesh | grep -aE 'usp|WiFi|WLD-SYNC'", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg; echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') i19=$(ps|grep -a boot_i1905d|grep -av grep|awk '{print $1}'|tr '\\n' ' ')", t=25)[0])
print("\nDONE-WLDBRINGBACK")
b.close()
