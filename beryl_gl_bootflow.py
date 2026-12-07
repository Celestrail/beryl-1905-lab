"""beryl_gl_bootflow.py - READ-ONLY. How far does gl-mesh's boot actually reach?
 [1] ALL log lines for current gl-mesh pid (no head limit)
 [2] rotated+current: does a 'WiFi' WLD sub / 'create subscription 2' / query_initialized / on_wld EVER appear?
 [3] does the boot reach run_mesh / ubus_init / add_common_mesh_methods / start_onboard stages?
 [4] REPORT2 present on PC? (check)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard + current pid ==")
cur = [p for p in R("ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()][0]
print(R("echo gl=" + cur + " wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] ALL lines for current gl-mesh (" + cur + ") ==")
print(R("grep -a 'gl-mesh\\[" + cur + "\\]' /var/log/gl-mesh", t=25)[0])

print("\n== [2] ANY 'WiFi' WLD sub / query / on_wld EVER (rotated + current) ==")
print(R("grep -ah 'create subscription 2\\|path WiFi\\|query initialized\\|query EndPoint\\|on_wld_initialized\\|run subscription active callback\\|wld_subscription\\|received root change Initialized' /var/log/gl-mesh /var/log/gl-mesh.* /var/log/island-glmesh.log 2>/dev/null | tail -20; echo ---count---; grep -ahc 'query initialized' /var/log/gl-mesh.* /var/log/gl-mesh 2>/dev/null | tr '\\n' ' '", t=30)[0])

print("\n== [3] boot-stage markers for current pid (did it reach run_mesh/ubus/onboard?) ==")
for kw in ("run_mesh","ubus_init","add_common_mesh_methods","start_onboard","onboard","roll_logs","i1905d is ready","connected to i1905d","recv fail"):
    c = R("grep -ac '" + kw + "' /var/log/gl-mesh", t=15)[0].strip()
    print("  %-28s = %s" % (kw, c))
print("distinct subscription ids ever created:")
print(R("grep -ao 'create subscription [0-9]*' /var/log/gl-mesh /var/log/gl-mesh.* 2>/dev/null | grep -o '[0-9]*$' | sort -n | uniq -c | tr '\\n' ' '; echo", t=25)[0])

print("\n== [5] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-BOOTFLOW (does gl-mesh reach run_mesh/wld-subscribe? -> exact trigger stop-point)")
b.close()
