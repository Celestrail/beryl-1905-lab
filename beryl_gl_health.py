"""beryl_gl_health.py - READ-ONLY. Is the open-base GL mesh stack still up after time/reboot?
 [0] uptime + whether daemons survived (if rebooted, procs=0 -> need re-apply of pkg/apply.sh)
 [1] proc liveness (single-instance? supervised WLD?)
 [2] COM/WiFi objects, i1905d beacon, gl-mesh subscription + initialized + topology
 [3] 195 block state + is 18.1 reachable now?
 [4] health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] uptime / reboot? ==")
print(R("uptime; echo ---boot-diff---; ls -la /proc/uptime; cat /proc/uptime | cut -d' ' -f1", t=30)[0])

print("\n== [1] daemon liveness ==")
print(R("echo i19=$(ps|grep -ac boot_i1905d) gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) "
        "amxrt=$(ps|grep -ac 'island/usr/bin/amxrt'); "
        "echo ---procs---; ps | grep -aE 'boot_|island/usr/sbin|island/usr/bin/amxrt' | grep -av grep", t=40)[0])

print("\n== [2] objects + gl-mesh state ==")
print(R("echo COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
        "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
        "195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)", t=40)[0])
print(R("ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|code' | head -4", t=40)[0])
print("topology:", R("ubus call gl-mesh get_topology 2>&1 | head -14", t=40)[0][:400])
print("i1905d beacon:", R("grep -ac 'TX src' /var/log/i1905d.log 2>/dev/null", t=30)[0], "lines")
print("last sub line:", R("grep -a 'subscription active' /var/log/gl-mesh 2>/dev/null | tail -1", t=30)[0][:150])

print("\n== [3] 195 reachability (from Beryl: is 195's fronthaul on br-lan?) ==")
print(R("echo ---br-lan hosts e0:1f:2b---; "
        "ubus call network.interface.lan status 2>/dev/null | grep -aiE 'addr|e0:1f' | head; "
        "ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b' ; "
        "echo ---dhcp leases---; grep -aiE '192.168.8.19[59]|192.168.8.200' /etc/dhcp*/leases /var/lib/dnsmasq/dhcp.leases 2>/dev/null | head", t=40)[0])

print("\n== [4] health ==")
print(R("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[0])
print("\nDONE-HEALTH (stack-up=keep-going; if procs=0 -> re-run pkg apply.sh; 18.1 reachability decides 195 path)")
b.close()
