"""beryl_gl_recheck.py - READ-ONLY. Before restarting gl-mesh:
 [1] current gl-mesh status (initialized + onbd_code + wps)
 [2] is WLD stable (same pid 3158?) and is it re-firing 'initialized change event' (flapping)?
 [3] WLD's current Initialized value via amx-cli (independent of gl-mesh)
 [4] run-glmesh.sh content (exact relaunch) + is gl-mesh supervised or one-shot?
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=30)[0])

print("\n== [1] gl-mesh status ==")
print(R("ubus call gl-mesh status 2>&1 | head -40", t=30)[0])

print("\n== [2] WLD stable? pid + recent init events ==")
print(R("echo wld-pids: $(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '); "
        "echo init-events: $(grep -ac 'initialized change event' /var/log/gl-mesh-wld 2>/dev/null); "
        "grep -a 'initialized change event' /var/log/gl-mesh-wld 2>/dev/null | tail -4", t=30)[0])

print("\n== [3] WLD Initialized value via amx-cli (independent reader) ==")
print(R("strings /opt/mtkmesh/island/usr/bin/amx-cli 2>/dev/null | grep -aiE 'get|dm|query|call|status|path' | sort -u | head; "
        "echo ---try---; /opt/mtkmesh/island/usr/bin/amx-cli --help 2>&1 | head -20", t=30)[0])

print("\n== [4] run-glmesh.sh + supervision ==")
print(R("cat /opt/mtkmesh/run-glmesh.sh; echo ---supervisor-check---; "
        "ps|grep -a run-glmesh|grep -av grep; echo '---'; "
        "grep -arn 'run-glmesh\\|boot_glmesh' /etc/init.d/ /opt/mtkmesh/*.sh 2>/dev/null | head", t=30)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-RECHECK (WLD stable at Initialized=1? -> gl-mesh restart flips initialized:true)")
b.close()
