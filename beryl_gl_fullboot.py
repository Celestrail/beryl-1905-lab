"""beryl_gl_fullboot.py - READ-ONLY. Full boot sequence for gl-mesh pid 31040 + query_initialized call sites.
 [1] raw tail -40 of /var/log/gl-mesh (complete 31040 boot)
 [2] ALL WLD-SYNC / query / init / i1905d-ready lines (whole file)
 [3] core.lua: who calls query_initialized / where the boot catch-up should fire
 [4] i1905d.log tail (what mesh events gl-mesh should react to)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
C = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/core.lua"

print("== [0] guard + gl pid ==")
print(R("echo gl-pids=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] raw tail -40 /var/log/gl-mesh ==")
print(R("tail -40 /var/log/gl-mesh", t=25)[0])

print("\n== [2] ALL WLD-SYNC / query / init lines (whole file) ==")
print(R("grep -an 'WLD-SYNC\\|query init\\|query EndPoint\\|on_wld\\|i1905d is ready\\|wait i1905d\\|mesh initialized\\|recv fail' /var/log/gl-mesh | tail -30", t=25)[0])

print("\n== [3] core.lua: query_initialized def + call sites ==")
print(R("strings " + C + " | grep -an 'query_initialized\\|query initialized\\|WLD-SYNC\\|on_wld_initialized\\|dm:object-changed\\|Initialized' | head -30", t=30)[0])

print("\n== [4] i1905d.log tail (mesh events) ==")
print(R("tail -8 /var/log/i1905d.log 2>&1", t=25)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-FULLBOOT (where the boot catch-up should fire / who calls query_initialized)")
b.close()
