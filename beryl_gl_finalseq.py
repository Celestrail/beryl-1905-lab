"""beryl_gl_finalseq.py - ordered final sequence: amxrt live -> WLD respawn (reconnects usp DM hub)
-> gl-mesh last (boot WLD-SYNC query answered) -> initialized:true + get_topology. 195 L2-blocked.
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

print("\n== [1] neutralize run-devinfo.sh (2nd amxrt would fail-bind pwhm_usp.sock); run-amxrt.sh owns it ==")

print(R("[ -f /opt/mtkmesh/run-devinfo.sh.bak ] || cp -a /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-devinfo.sh.bak; "
        "printf '#!/bin/sh\\nexit 0\\n' > /opt/mtkmesh/run-devinfo.sh; cat /opt/mtkmesh/run-devinfo.sh", t=30)[0])
print("amxrt:", pids("island/usr/bin/amxrt"), "(expect 1 live; if 0 -> supervised loop will bring it in ~5s)")
time.sleep(6)
print("amxrt now:", pids("island/usr/bin/amxrt"))

print("\n== [2] WLD respawn against LIVE amxrt ==")
for pid in pids("boot_wld"):
    R("kill -9 " + pid, t=15)
time.sleep(14)
print("wld child:", pids("boot_wld"))
print(R("echo ---wld---; tail -3 /var/log/gl-wldsup.log; echo ---init---; "
        "grep -a 'WLD-SYNC' /var/log/gl-mesh-wld | tail -3; "
        "echo ---usp-reconnect---; pidw=$(ps|grep -a 'boot_wld'|grep -av grep|awk '{print $1}'|head -1); "
        "ls -l /proc/$pidw/fd 2>/dev/null | grep -c socket; cat /proc/net/unix | grep -a pwhm_usp", t=40)[0])
time.sleep(25)
print("COM:", R("ubus list 2>/dev/null | grep -ac X_PRPLWARE-COM", t=30)[0].strip(),
      "WiFi:", R("ubus list 2>/dev/null | grep -ac '^WiFi'", t=30)[0].strip())

print("\n== [3] gl-mesh LAST; watch 90s ==")
for pid in pids("boot_glmesh"):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/run-glmesh.sh' 2>/dev/null", t=20)
R("setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &", t=20)
for i in range(9):
    time.sleep(10)
    out,_ = R("echo t+%d; grep -a 'query initialized state\\|on_wld_initialized\\|mesh initialized' /var/log/gl-mesh | tail -1; "
              "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '" % ((i+1)*10), t=30)
    print(out.replace("\n"," | ").strip())
print("--topo--")
print(R("ubus call gl-mesh get_topology 2>&1 | head -12", t=40)[0][:400])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-FINSEQ (initialized:true + get_topology = fire 195 reset window -> adoption)")
b.close()
