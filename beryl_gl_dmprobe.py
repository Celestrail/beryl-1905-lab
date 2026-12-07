"""beryl_gl_dmprobe.py - READ-ONLY. Why gl-mesh's 'query initialized state' DM read returns empty
while WLD is initialized. [1] new gl-mesh (10295) log tail; [2] WLD dm-error log tail;
[3] what ubus methods does the amxb-ubus backend register (strings on the .so);
[4] probe candidate DM-read methods on the WiFiController object; [5] is WLD connected to
pwhm_usp.sock (the DM-bridge socket)?
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [1] new gl-mesh log (since 10:23) ==")
print(R("grep -a '10:2[3-9]' /var/log/gl-mesh | tail -16", t=40)[0])

print("\n== [2] WLD log: any dm-get/query errors ==")
print(R("grep -aniE 'dm|get_dm|query|fail|error' /var/log/gl-wldsup.log | grep -av 'No function' | tail -14", t=40)[0])

print("\n== [3] amxb-ubus backend: registered ubus method/object names ==")
print(R("strings -a /usr/bin/mods/amxb/05-mod-amxb-ubus.so | grep -aE '^(get|set|dm_|notify|status|info|query|call|amx)' | sort -u | head -20; "
        "echo ---usp-backend---; strings -a /usr/bin/mods/usp/mod-amxb-usp.so | grep -aE '^(get|set|dm_|notify|status|info|query|call|amx)' | sort -u | head -20", t=60)[0])
print(R("strings -a /usr/bin/mods/amxb/05-mod-amxb-ubus.so | grep -aE 'ubus|method|dm_' | sort -u | head -30", t=40)[0])

print("\n== [4] probe DM-read method candidates on X_PRPLWARE-COM_WiFiController ==")
for m in ("get", "get_dm", "dm_get", "get_properties", "query", "status", "info"):
    out = R("timeout 8 ubus call X_PRPLWARE-COM_WiFiController " + m + " 2>&1 | head -3", t=20)[0]
    print("%-14s -> %s" % (m, out.strip().replace("\n", " | ")[:140]))

print("\n== [5] pwhm_usp.sock: who's on it? ==")
print(R("ls -la /var/run/pwhm_usp.sock 2>/dev/null; echo ---unix-sockets---; "
        "cat /proc/net/unix 2>/dev/null | grep -aiE 'pwhm|usp|amx' | head -6; "
        "echo ---wld-fds---; pid=$(ps|grep -a 'boot_wld'|grep -av grep|awk '{print $1}'|head -1); "
        "echo wld=$pid; ls -l /proc/$pid/fd 2>/dev/null | grep -aiE 'socket|usp' | head -8", t=50)[0])
print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-DMPROBE (method-name + usp-socket-connection truth -> the exact DM-bridge fix)")
b.close()
