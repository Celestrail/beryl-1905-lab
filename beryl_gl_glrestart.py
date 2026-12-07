"""beryl_gl_glrestart.py - WLD already 'initialized' (event sent 10:15:45); restart ONLY gl-mesh
so its boot-time '[WLD-SYNC] query initialized state' reads Initialized=true -> set_initialized(true).
 WLD/i1905d/amxrt stay single-instance and untouched. 195 L2-blocked throughout.
 [1] confirm WLD single + initialized (log) + COM/WiFi
 [2] kill ONLY boot_glmesh (single) + relaunch run-glmesh.sh ONCE
 [3] watch 60s: gl-mesh log for 'initialized' / 'query initialized state completed' / 'on_wld_initialized' /
     'mesh initialized, mode'; ubus status.initialized; get_topology register
 [4] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] WLD single + initialized + COM/WiFi ==")
print("wld-sup:", pids("run-wld"), "wld:", pids("boot_wld"),
      "gl:", pids("boot_glmesh"), "i19:", pids("boot_i1905d"))
print(R("echo COM=$(ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM) WiFi=$(ubus list 2>/dev/null|grep -ac '^WiFi')", t=30)[0])
print("WLD-init log:", R("grep -a 'WLD-SYNC' /var/log/gl-mesh-wld 2>/dev/null | tail -3", t=30)[0])

print("\n== [2] restart ONLY gl-mesh (once) ==")
for pid in pids("boot_glmesh"):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/run-glmesh.sh' 2>/dev/null", t=20)
time.sleep(3)
R("setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &", t=20)
time.sleep(8)
glp = pids("boot_glmesh")
print("gl-mesh now:", glp)

print("\n== [3] watch gl-mesh init (60s) ==")
for i in range(6):
    time.sleep(10)
    out,_ = R("echo t+%d; grep -a 'query initialized state completed\\|on_wld_initialized\\|mesh initialized\\|WLD-SYNC' /var/log/gl-mesh | tail -2; "
              "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' ' " % ((i+1)*10), t=30)
    print(out.replace("\n", " | "))
print("--get_topology--")
print(R("ubus call gl-mesh get_topology 2>&1 | head -14", t=40)[0][:400])
print("--onbd scan--")
print(R("ubus call gl-mesh onbd_scan_status 2>&1 | head -6", t=40)[0][:200])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-GLRESTART (initialized:true + get_topology register = fire 195 reset window -> adoption)")
b.close()
