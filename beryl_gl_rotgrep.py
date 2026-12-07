"""beryl_gl_rotgrep.py - READ-ONLY. Grep rotated + sibling gl-mesh logs for WLD-SYNC/query evidence.
 [1] all rotated gl-mesh.* + island-glmesh.log + gl-mesh-fg/run logs: WLD-SYNC / query initialized / on_wld / empty response
 [2] which log file + which pid ever issued a query, and its RESULT (completed vs failed)
 [3] current i1905d->gl-mesh message traffic (what i1905d is telling gl-mesh right now)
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

print("\n== [1] rotated/sibling gl-mesh logs: any WLD-SYNC or query lines EVER ==")
print(R("ls -la /var/log/ | grep -ai 'gl-mesh\\|glm' ; echo ---grep---; "
        "grep -ahl 'WLD-SYNC\\|query initialized\\|on_wld_initialized' /var/log/gl-mesh* /var/log/island-glmesh.log /var/log/gl-mesh-fg.log /var/log/gl-mesh-run.log /var/log/gl-run-glmesh*.log 2>/dev/null", t=30)[0])
print(R("grep -ah 'WLD-SYNC\\|query initialized\\|query EndPoint\\|empty response' /var/log/gl-mesh.* /var/log/island-glmesh.log /var/log/gl-mesh-fg.log /var/log/gl-mesh-run.log /var/log/gl-run-glmesh*.log 2>/dev/null | tail -20; echo ---count---; grep -ach 'WLD-SYNC' /var/log/gl-mesh.* 2>/dev/null | tr '\\n' ' '", t=30)[0])

print("\n== [2] what did any past query conclude (completed vs failed)? ==")
print(R("grep -ah 'query initialized state\\|query EndPoint\\|on_wld_initialized\\|mesh initialized' /var/log/gl-mesh.* /var/log/island-glmesh.log 2>/dev/null | tail -12", t=30)[0])

print("\n== [3] i1905d -> gl-mesh message stream right now (vendor.lua recv side) ==")
print(R("tail -6 /var/log/i1905d.log; echo ---gl-mesh-recv---; grep -a 'recv\\|i1905d' /var/log/gl-mesh | tail -8", t=25)[0])

print("\n== [4] child report status (REPORT2 present?) ==")
print(R("ls -la /var/log/gl-mesh | head -2; echo (pc-side checked separately)", t=15)[0])

print("\n== [5] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ROTGREP (did ANY boot ever run query_initialized? -> trigger-side gap size)")
b.close()
