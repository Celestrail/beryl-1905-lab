"""beryl_gl_wldsig.py - READ-ONLY. What can gl-mesh's WLD-liveness check actually see?
 [1] ubus objects matching wld/i1905d/amxrt/device-info (what gl-mesh proc_running/ubus_exist could key on)
 [2] ps process names (what a PIDs-scan would see)
 [3] current gl-mesh boot tail (lines after subscription-active)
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

print("\n== [1] ubus objects matching wld/i1905d/amxrt/device-info ==")
print(R("ubus list 2>/dev/null | grep -aiE 'wld|i1905d|amxrt|device-info|DeviceInfo|beerocks' | head -15; echo ---count---; ubus list 2>/dev/null | wc -l", t=30)[0])

print("\n== [2] ps process names (what a PID-scan would see) ==")
print(R("ps | grep -aiE 'eco|wld|amxrt|i1905d' | grep -av grep | head -12", t=20)[0])

print("\n== [3] current gl-mesh boot tail ==")
gl = [p for p in R("ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()]
g = gl[0] if gl else "?"
print("gl=" + g)
print(R("grep -a 'gl-mesh\\[" + g + "\\]' /var/log/gl-mesh | tail -10", t=20)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-WLDSIG (which liveness signal gl-mesh could key its on_wld_started on)")
b.close()
