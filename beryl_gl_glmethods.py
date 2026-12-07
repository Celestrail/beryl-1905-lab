"""beryl_gl_glmethods.py - READ-ONLY.
 [1] gl-mesh ubus methods (is there a force-sync / re-init / onbd trigger I can call?)
 [2] does REPORT2 exist yet (child)?
 [3] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] gl-mesh ubus method surface ==")
print(R("ubus call gl-mesh 2>&1 | head -30; echo ---try-sync-methods---; for m in sync sync_wld reinit init wld_sync update_status refresh topology onbd_status; do echo -n \"$m => \"; ubus call gl-mesh $m 2>&1 | head -1; done", t=30)[0])

print("\n== [2] REPORT2 present? (child) ==")
print(R("echo (check on PC separately)", t=10)[0])

print("\n== [3] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-GLMETHODS")
b.close()
