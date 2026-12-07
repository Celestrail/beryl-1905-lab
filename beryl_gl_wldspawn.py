"""beryl_gl_wldspawn.py - READ-ONLY. Did gl-mesh ever attempt start_wld / reach SM-waiting / error on wld?
 [1] full /var/log/gl-mesh (+rotated): start_wld / start_proc / proc_running / 'waiting' / 'wld' lines
 [2] any ERR/err lines mentioning wld / subscribe / SM / state
 [3] what does the boot log say AFTER 'subscription active 1' (the silence region) for current pid
 [4] guard + health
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

print("\n== [1] any start_wld / start_proc / proc_running / waiting / wld lines EVER ==")
print(R("grep -ahn 'start_wld\\|start_proc\\|proc_running\\|waiting\\|waiting for wld\\|on_wld' /var/log/gl-mesh /var/log/gl-mesh.* /var/log/island-glmesh.log 2>/dev/null | tail -25; echo ---wld-mentions---; grep -ahn 'wld' /var/log/gl-mesh /var/log/gl-mesh.* 2>/dev/null | grep -avi 'WLD-SYNC\\|subscription\\|AMX' | tail -15", t=30)[0])

print("\n== [2] any ERR lines about wld/subscribe/SM/state ==")
print(R("grep -ahn 'err' /var/log/gl-mesh /var/log/gl-mesh.* 2>/dev/null | grep -ai 'wld\\|subscri\\|state\\|start\\|proc\\|sm' | tail -15", t=30)[0])

print("\n== [3] current-pid boot log after subscription-active (the silence) ==")
gl = [p for p in R("ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()]
g = gl[0] if gl else "?"
print(R("awk -v p='gl-mesh["+g+"]' 'index($0,p)' /var/log/gl-mesh | tail -12", t=20)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-WLDSPAWN (did gl-mesh attempt start_wld / reach SM-waiting / error?)")
b.close()
