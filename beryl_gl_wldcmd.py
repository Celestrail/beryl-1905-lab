"""beryl_gl_wldcmd.py - READ-ONLY. WLD's exact running command + does it match what gl-mesh's proc_running keys on?
 [1] full cmdline of WLD eco proc (native vs wrapper)
 [2] is there a native 'eco /etc/amx/wld/wld.lua' anywhere? (the command gl-mesh would recognize)
 [3] REPORT3 poll
 [4] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=40):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] WLD eco exact cmdline ==")
wp = [p for p in R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()][0]
print(R("tr '\\0' ' ' < /proc/" + wp + "/cmdline; echo; echo ---env-LD---; tr '\\0' '\\n' < /proc/" + wp + "/environ | grep -a LD_LIBRARY_PATH", t=20)[0])

print("\n== [2] any native 'eco /etc/amx/wld/wld.lua' process? (what gl-mesh would recognize) ==")
print(R("ps | grep -a 'amx/wld/wld.lua' | grep -av grep; echo ---count-native---; ps | grep -a 'amx/wld/wld.lua' | grep -av grep | wc -l; echo ---count-ours---; ps | grep -a 'boot_wld' | grep -av grep | wc -l", t=20)[0])

print("\n== [3] REPORT3 poll ==")
print(R("echo (checked on PC separately)", t=10)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-WLDCMD (does our WLD match gl-mesh's proc_running key? -> the owner-fix is 'run WLD as the native command' or 'align the instance')")
b.close()
