"""beryl_gl_ubuslisten.py - READ-ONLY. Does the plain ubus channel carry WLD's Initialized change?
Capture 'ubus listen' traffic across a WLD kill+respawn; grep for WiFi/Initialized/AMX events.
Also re-check WLD churn (210 respawns = 1 per my kills + ?) and whether it's actually stable now.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard + WLD stability check (watch 20s) ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
pids = []
for i in range(10):
    pids.append(R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=12)[0].strip())
    time.sleep(2)
print("wld pids x10@2s:", " | ".join(pids))
print("respawn-count:", R("grep -ac 'respawn in 4s' /var/log/gl-wldsup.log", t=15)[0].strip())

print("\n== [1] ubus listen capture across WLD respawn (plain ubus, ~30s) ==")
# start capture in bg on device (setsid, log to file)
R("rm -f /tmp/ubus_listen.log; setsid sh -c 'ubus listen > /tmp/ubus_listen.log 2>&1' & sleep 1; echo capture-started; ps|grep -a 'ubus listen'|grep -av grep", t=25)[0]
wp = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("killing wld eco", wp)
R("kill %s 2>/dev/null" % wp, t=15)
time.sleep(28)  # let respawn + initialized fire
R("pkill -f 'ubus listen' 2>/dev/null; sleep 1", t=15)
out = R("echo ---lines---; wc -l < /tmp/ubus_listen.log; echo ---wifi/init hits---; grep -ac 'WiFi\\|Initialized' /tmp/ubus_listen.log; grep -a 'WiFi\\|Initialized' /tmp/ubus_listen.log | head -20; echo ---object-changed---; grep -ac 'object-changed\\|AMX\\|amx' /tmp/ubus_listen.log; grep -ai 'amx\\|dm:' /tmp/ubus_listen.log | head -10", t=30)[0]
print(out)

print("\n== [2] WLD back + gl-mesh health ==")
print(R("echo wld-now=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '); ubus call gl-mesh status 2>&1 | grep -a 'initialized'; echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [3] REPORT4 poll ==")
f = os.path.join(os.getcwd(), "wld_disasm", "REPORT4.md")
print("REPORT4:", os.path.exists(f), os.path.getsize(f) if os.path.exists(f) else 0)
print("\nDONE-UBUSLISTEN")
b.close()
