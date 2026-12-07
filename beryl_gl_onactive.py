"""beryl_gl_onactive.py - READ-ONLY. amx.lua on_active dispatch + who sets on_active in gl-mesh.
 [1] amx.lua lines 260-340 (activate_subscription + on_active invocation)
 [2] amx.lua: M.subscribe default event_types + quiet_retry handling
 [3] island: does gl-mesh set on_active anywhere (plain modules only)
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

A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
print("\n== [1] amx.lua 260-340 (activate + on_active) ==")
print(R("sed -n '260,340p' " + A, t=20)[0])

print("\n== [2] M.subscribe options handling (564-615) ==")
print(R("sed -n '564,615p' " + A, t=20)[0])

print("\n== [3] island plain modules: on_active / quiet_retry / wld_subscription usage ==")
GLUA = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl"
print(R("grep -rn 'on_active\\|wld_subscription\\|quiet_retry\\|query_initialized\\|wld_initialized' " + GLUA + " 2>/dev/null | grep -av Binary | head -20", t=30)[0])

print("\n== [4] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ONACTIVE (does amx.lua invoke on_active on activation? who sets it?)")
b.close()
