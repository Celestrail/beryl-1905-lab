"""beryl_gl_svcshape2.py - narrow re-probe of GL service registry API."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] init.d scripts that call 'service add' (narrow: /etc/init.d only) ==")
print(R("grep -ls 'service add' /etc/init.d/* 2>/dev/null; echo ---sample-lines---; grep -sh 'service add' /etc/init.d/* 2>/dev/null | head -8", t=30)[0])

print("\n== [2] the GL service ubus object: exact methods ==")
print(R("ubus -L -t 10 call service 2>&1 | head -20; echo ---list-svc-help---; ubus call service list 2>&1 | head -40", t=40)[0])

print("\n== [3] any 'gl-mesh' service registered right now? ==")
print(R("ubus call service list 2>&1 | grep -a -A6 gl-mesh; echo ---count-svc---; ubus call service list 2>&1 | grep -ac '\"instances\"'", t=40)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-SVC2")
b.close()
