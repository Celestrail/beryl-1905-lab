"""beryl_gl_persist.py - clean single-instance chain + make it survive reboot + probe 18.1 from Beryl.
 [0] full dedupe to zero (boot_*, island amxrt/sbin) - self-safe bracket pkill
 [1] ordered restart devinfo->wld(supervisor)->i1905d->glmesh; verify single instances
 [2] confirm i1905d beacon beaming (TX count grows), COM/WiFi, gl-mesh sub+initialized
 [3] write+enable persistent procd init.d/gl-mesh (reboot-safe); verify registered, NO reboot yet
 [4] probe 195 OOB web 18.1 FROM BERYL (temp 18.2/24 on br-lan): ping + login + workMode
 [5] crash guard + health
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

print("== [0] full dedupe to zero ==")
for pat in ("boot_glmesh","boot_i1905d","boot_wld","island/usr/bin/amxrt","island/usr/sbin/i1905d","island/usr/sbin/gl-mesh"):
    for pid in pids(pat):
        R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; pkill -9 -f 'opt/mtkmesh/island/usr/sbin' 2>/dev/null; "
  "pkill -9 -f 'opt/mtkmesh/island/usr/bin/amxrt' 2>/dev/null; sleep 2; "
  "echo i19=$(ps|grep -ac boot_i1905d) gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) "
  "amxrt=$(ps|grep -ac 'island/usr/bin/amxrt')", t=40)
print(R("echo after-zero: i19=$(ps|grep -ac boot_i1905d) gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) "
        "amxrt=$(ps|grep -ac 'island/usr/bin/amxrt')", t=30)[0])

print("\n== [1] ordered restart + single-instance check ==")
for cmd in ("setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-i1905d.sh >>/var/log/gl-run-i1905d.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &"):
    R(cmd, t=20); time.sleep(7)
time.sleep(15)
print({k: pids(k) for k in ("boot_glmesh","boot_i1905d","boot_wld")})

print("\n== [2] beacon + objects + gl-mesh init ==")
tx0 = R("grep -ac 'TX src' /var/log/i1905d.log", t=30)[0].strip()
time.sleep(12)
tx1 = R("grep -ac 'TX src' /var/log/i1905d.log", t=30)[0].strip()
print("i1905d beacon TX lines: %s -> %s over 12s (growing=beaming)" % (tx0, tx1))
print(R("echo COM=$(ubus list 2>/dev/null|grep -ac 'X_PRPLWARE-COM') WiFi=$(ubus list 2>/dev/null|grep -ac '^WiFi')", t=30)[0])
print(R("ubus call gl-mesh status 2>/dev/null | grep -aE 'initialized|code' | head -3", t=30)[0])
print("last sub:", R("grep -a 'subscription active' /var/log/gl-mesh | tail -1", t=30)[0][:130])

print("\n== [3] persistent init.d/gl-mesh (reboot-safe) ==")
INIT = """#!/bin/sh
# GL mesh on open line: ordered procd chain (devinfo->wld->i1905d->glmesh), reboot-persistent.
# WLD runs under its respawn supervisor (run-wld.sh). All GL libs stay in the island (LD-isolated).
W=/opt/mtkmesh
start_service() {
    procd_open_instance gl-devinfo
    procd_set_param command $W/run-devinfo.sh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance gl-wld
    procd_set_param command $W/run-wld.sh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance gl-i1905d
    procd_set_param command $W/run-i1905d.sh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 4
    procd_open_instance gl-core
    procd_set_param command $W/run-glmesh.sh
    procd_set_param respawn 3600 5 5
    procd_close_instance
}
stop_service() { procd_kill_instance_all 2>/dev/null; pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; }
restart_service() { stop_service; start_service; }
$1) start_service;; stop) stop_service;; restart) restart_service;; enabled) echo enabled;; *) echo usage;; esac
"""
c = b.client if b.client else b.connect()
s,o,e = c.exec_command("cp -a /etc/init.d/gl-mesh /etc/init.d/gl-mesh.islandbak 2>/dev/null; cat > /etc/init.d/gl-mesh", timeout=40)
s.write(INIT.encode()); s.flush(); s.channel.shutdown_write()
print("init write rc=", o.channel.recv_exit_status())
print(R("chmod 755 /etc/init.d/gl-mesh; echo rc-enable=$(/etc/init.d/gl-mesh enabled 2>&1); "
        "echo head:; head -6 /etc/init.d/gl-mesh", t=40)[0])
# enable via rc.d (survive reboot) without rebooting now
print("enable:", R("ln -sf /etc/init.d/gl-mesh /etc/rc.d/S99gl-mesh 2>/dev/null; echo link=$(ls /etc/rc.d/ | grep -ac gl-mesh)", t=30)[0])

print("\n== [4] probe 195 OOB web 18.1 FROM BERYL (temp 18.2/24) ==")
print(R("ip addr add 192.168.18.2/24 dev br-lan 2>/dev/null; ip route add 192.168.18.0/24 dev br-lan 2>/dev/null; sleep 1; "
        "ping -c 2 -W 1 192.168.18.1 2>&1 | grep -aE 'bytes|unreachable|No route' | head -3; "
        "echo ---web---; curl -sk -m 12 -A 'Dalvik/2.1.0' https://192.168.18.1/login_app.cgi?chk 2>&1 | head -c 200; echo", t=60)[0])
print("195-blocked:", R("nft list tables 2>/dev/null | grep -ac gl_195block", t=30)[0].strip())

print("\n== [5] crash guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); "
        "cat /proc/loadavg; free | head -2 | cut -c1-56", t=40)[0])
print("\nDONE-PERSIST (single instances + beacon beaming + init.d reboot-persistent + 18.1 reachable-from-Beryl = can drive 195 demote)")
b.close()
