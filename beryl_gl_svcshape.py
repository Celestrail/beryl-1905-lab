"""beryl_gl_svcshape.py - READ-ONLY.
 [1] find existing callers of 'ubus call service add' on Beryl -> exact param shape
 [2] full service list JSON (is there a gl-mesh entry / wld instance already?)
 [3] REPORT3 poll
 [4] guard + health
"""
import os, sys, time, glob
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] existing 'service add' callers (shape of the API) ==")
print(R("grep -rsl 'service add' /etc/init.d/ /lib/functions/ /usr/lib/ /etc/uci/ 2>/dev/null | head -10; echo ---contexts---; grep -rsah 'service add' /etc/init.d/ /lib/functions/ /usr/lib/ 2>/dev/null | head -12; echo ---adguardhome-init---; sed -n '1,60p' /etc/init.d/adguardhome 2>/dev/null | grep -a -n 'service\\|ubus' | head", t=40)[0])

print("\n== [2] full GL service list (top-level services + their instances) ==")
print(R("ubus call service list 2>&1 | head -60", t=25)[0])

print("\n== [3] REPORT3 poll ==")
f = os.path.join(os.getcwd(), "wld_disasm", "REPORT3.md")
print("REPORT3:", os.path.exists(f), os.path.getsize(f) if os.path.exists(f) else 0)

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-SVC (service add param shape + current registry -> the exact cutover command is nameable)")
b.close()
