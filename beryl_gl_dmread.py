"""beryl_gl_dmread.py - READ-ONLY, tight. Is WLD's live DM hub serving property values?
 [1] state: wld/i19/gl pids, amxrt, COM/WiFi, usp sock owner
 [2] ODL: where is 'Initialized' defined - which object path? (wld_definitions line 5 context)
 [3] live DM value: ubus object X_PRPLWARE-COM_WiFi - does it carry 'Initialized'/'ConnectionStatus'
     (ubus call X_PRPLWARE-COM_WiFiController.* get) + amx-cli get (LD env, 25s, then pkill amx-cli)
 [4] gl-mesh log tail (new pid since 10:23) - any new WLD-SYNC lines at all?
 [5] i1905d log tail + WLD log last 6
 [6] guard + health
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

print("== [1] state ==")
print("wld-sup:", pids("run-wld"), "wld:", pids("boot_wld"), "gl:", pids("boot_glmesh"),
      "i19:", pids("boot_i1905d"), "amxrt:", pids("island/usr/bin/amxrt"))
print(R("echo COM=$(ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM) WiFi=$(ubus list 2>/dev/null|grep -ac '^WiFi') "
        "195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block)", t=40)[0])

print("\n== [2] ODL: Initialized definition context ==")
print(R("sed -n '1,14p' /etc/amx/wld/wld_definitions.odl", t=40)[0])
print(R("grep -an 'Initialized\\|ConnectionStatus' /etc/amx/wld/wld_definitions.odl /etc/amx/wld/wld_endpoint.odl 2>/dev/null | head -8", t=40)[0])

print("\n== [3] live DM values ==")
out = R("echo ---ubus-com-wifi-objects---; ubus list | grep -a 'X_PRPLWARE-COM_WiFi' | head -6; "
        "echo ---WiFi-object-methods---; ubus call WiFi info 2>&1 | head -4; ubus call WiFi get 2>&1 | head -4; "
        "echo ---amx-cli-get-WiFi---; export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib; "
        "timeout 25 /opt/mtkmesh/island/usr/bin/amx-cli -s get WiFi 2>&1 | head -14; "
        "echo ---amx-cli-get-Initialized---; timeout 25 /opt/mtkmesh/island/usr/bin/amx-cli -s get WiFi.Initialized 2>&1 | head -6; "
        "pkill -9 -f 'amx-cli' 2>/dev/null; echo amxcli-left=$(ps|grep -ac amx-cli)", t=90)[0]
print(out)

print("\n== [4] gl-mesh log tail (new pid) ==")
print(R("tail -14 /var/log/gl-mesh", t=40)[0])

print("\n== [5] i1905d + WLD tails ==")
print("i19:", R("tail -4 /var/log/i1905d.log", t=30)[0])
print("wld:", R("tail -6 /var/log/gl-wldsup.log", t=30)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-DMREAD (Initialized value served = DM alive -> 195 window; empty/absent = patch ODL/include)")
b.close()
