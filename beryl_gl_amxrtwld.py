"""beryl_gl_amxrtwld.py - fix the real gap: amxrt (AMX host) is DEAD -> WLD cannot init -> no
initialized event -> gl-mesh stays false. Also: devinfo supervisor died silently; amx-cli clobbered.
 [0] guard + why devinfo sup died (log) + amxrt truth
 [1] start supervised amxrt (respawn loop) + verify amxrt alive
 [2] kill WLD child -> supervisor respawns -> WLD connects to AMX + reaches 'initialized' +
     re-broadcasts the event
 [3] restart gl-mesh ONCE (fresh AMX sub) -> watch WLD-SYNC reaction 90s
 [4] decision: initialized / get_topology; guard + health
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

print("== [0] guard + devinfo-sup death cause ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("devinfo log:", R("tail -8 /var/log/gl-run-devinfo.log 2>/dev/null", t=30)[0])
SUP = ("#!/bin/sh\ncd /\n"
       "export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib\n"
       "export ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)\n"
       "while :; do\n"
       "  /opt/mtkmesh/island/usr/bin/amxrt /etc/amx/device-info/device-info.odl\n"
       "  echo \"[AMXRT-SUP] amxrt exited rc=$? - respawn 5s\" >>/var/log/gl-amxrt-sup.log 2>/dev/null\n"
       "  sleep 5\n"
       "done\n")
c = b.client if b.client else b.connect()
s,o,e = c.exec_command("cat > /opt/mtkmesh/run-amxrt.sh", timeout=40)
s.write(SUP.encode()); s.flush(); s.channel.shutdown_write()
print("amxrt-sup write rc=", o.channel.recv_exit_status())
for pid in pids("island/usr/bin/amxrt"):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/run-amxrt.sh' 2>/dev/null", t=20)
R("setsid sh /opt/mtkmesh/run-amxrt.sh >>/var/log/gl-amxrt-sup.log 2>&1 </dev/null &", t=20)
time.sleep(12)
print("amxrt now:", pids("island/usr/bin/amxrt"), "| sup:", pids("run-amxrt"))
print(R("tail -4 /var/log/gl-amxrt-sup.log 2>/dev/null", t=30)[0])

print("\n== [2] respawn WLD child (AMX host now live) ==")
for pid in pids("boot_wld"):
    R("kill -9 " + pid, t=15)
time.sleep(12)
print("wld child:", pids("boot_wld"))
print(R("echo ---wld-log---; tail -5 /var/log/gl-wldsup.log; echo ---init---; "
        "grep -a 'WLD-SYNC' /var/log/gl-mesh-wld | tail -3", t=40)[0])
time.sleep(20)
print("init-state:", R("ubus list 2>/dev/null | grep -ac X_PRPLWARE-COM", t=30)[0].strip(),
      "COM objects; wld-init-lines:", R("grep -ac 'WLD-SYNC' /var/log/gl-mesh-wld", t=30)[0].strip())

print("\n== [3] restart gl-mesh once; watch 90s ==")
for pid in pids("boot_glmesh"):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/run-glmesh.sh' 2>/dev/null", t=20)
R("setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &", t=20)
for i in range(9):
    time.sleep(10)
    out,_ = R("echo t+%d; grep -a 'WLD-SYNC\\|on_wld_initialized\\|root change Initialized\\|subscription active' /var/log/gl-mesh | tail -2; "
              "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '" % ((i+1)*10), t=30)
    print(out.replace("\n"," | ").strip())
print("--topo--")
print(R("ubus call gl-mesh get_topology 2>&1 | head -12", t=40)[0][:400])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-AMXRTWLD (initialized:true + get_topology = fire 195 reset window -> adoption)")
b.close()
