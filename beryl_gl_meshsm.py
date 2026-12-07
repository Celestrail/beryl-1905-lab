"""beryl_gl_meshsm.py - READ-ONLY. Router-side SM/trigger facts.
 [1] full gl-mesh ubus method list (ubus call gl-mesh error text)
 [2] /var/log/sm + /var/log/gl-mesh-sm + state machine logs
 [3] current router /etc/init.d/gl-mesh (is it our 1038B version?)
 [4] i1905d -> gl-mesh message traffic (any state transitions?)
 [5] guard + health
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

print("\n== [1] gl-mesh ubus object methods ==")
print(R("ubus call gl-mesh 2>&1 | head -20; echo ---; ubus call gl-mesh status '{}' 2>&1 | head -3", t=25)[0])

print("\n== [2] SM / wld-start logs ==")
print(R("ls /var/log/ | grep -ai 'sm\\|state\\|mesh' ; echo ---; grep -ai 'on_wld\\|start_wld\\|wld_started\\|state_machine\\|subscribe_wld' /var/log/gl-mesh 2>/dev/null | tail -8", t=25)[0])

print("\n== [3] live init.d/gl-mesh version ==")
print(R("wc -c /etc/init.d/gl-mesh; grep -c 'run-glmesh' /etc/init.d/gl-mesh; echo ---head---; head -8 /etc/init.d/gl-mesh", t=20)[0])

print("\n== [4] i1905d recent TX/RX (any state msg to gl-mesh?) ==")
print(R("tail -8 /var/log/i1905d.log", t=20)[0])

print("\n== [5] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-MESHSM")
b.close()
