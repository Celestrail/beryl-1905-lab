"""beryl_gl_wldlast.py - land the WLD 'Initialized' change-event LIVE on an already-subscribed
gl-mesh. gl-mesh pid 7097 has been AMX-subscribed since 10:40:44; WLD's initialized change event
only lands while gl-mesh listens. So: respawn the WLD child (its re-init re-fires the event),
watch gl-mesh for 'received root change Initialized' / on_wld_initialized / status.initialized
/ get_topology. If the event path doesn't land, do the OTHER ordering: restart gl-mesh LAST so its
boot catch-up query hits an already-initialized WLD. 195 L2-blocked throughout.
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
def gl_watch(tag, secs):
    for i in range(secs // 10):
        time.sleep(10)
        out,_ = R("echo %s t+%d; grep -a 'received root change Initialized\\|on_wld_initialized\\|query initialized state\\|mesh initialized' /var/log/gl-mesh | tail -1; "
                   "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '" % (tag, (i+1)*10), t=30)
        print(out.replace("\n"," | ").strip())
    print(tag, "--topo--", R("ubus call gl-mesh get_topology 2>&1 | head -6", t=40)[0][:300])

print("== [0] guard + state ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
print("amxrt:", pids("island/usr/bin/amxrt"), "wld-sup:", pids("run-wld"), "wld:", pids("boot_wld"),
      "gl:", pids("boot_glmesh"), "i19:", pids("boot_i1905d"))
print("COM:", R("ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM", t=30)[0].strip(),
      "WiFi:", R("ubus list 2>/dev/null|grep -ac '^WiFi'", t=30)[0].strip())
print("gl-mesh sub-active lines:", R("grep -ac 'subscription active' /var/log/gl-mesh", t=30)[0].strip())

print("\n== [1] PATH-1: respawn WLD child (event lands on live-subscribed gl-mesh) ==")
last_init = R("grep -a 'WLD-SYNC' /var/log/gl-mesh-wld | tail -1", t=30)[0].strip()
print("pre-WLD-init-line:", last_init)
for pid in pids("boot_wld"):
    print("killing WLD child", pid)
    R("kill -9 " + pid, t=15)
time.sleep(15)
print("wld now:", pids("boot_wld"))
print(R("echo ---new-wld-init---; grep -a 'WLD-SYNC' /var/log/gl-mesh-wld | tail -2; "
        "echo ---COM---; ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM", t=40)[0])
gl_watch("P1", 50)
ok = "true" in R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=30)[0]
print("PATH-1 initialized now:", ok)

if not ok:
    print("\n== [2] PATH-2: gl-mesh LAST (boot query hits already-initialized WLD) ==")
    for pid in pids("boot_glmesh"):
        R("kill -9 " + pid, t=15)
    R("pkill -9 -f 'opt/mtkmesh/run-glmesh.sh' 2>/dev/null", t=20)
    R("setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &", t=20)
    time.sleep(10)
    gl_watch("P2", 50)
    ok = "true" in R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=30)[0]
    print("PATH-2 initialized now:", ok)

print("\n== [3] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-WLDLAST (initialized:true + get_topology = fire 195 reset window -> adoption)")
b.close()
