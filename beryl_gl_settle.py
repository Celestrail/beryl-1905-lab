"""beryl_gl_settle.py - READ-ONLY. Wait for WLD ODL objects to register, then re-verify.
No restarts, no 195 change, no WLD/glmesh mutation. Pure observation.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

print("== [0] immediate snapshot ==")
print(R("echo t0: COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
        "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
        "wld=$(ps|grep boot_wld|grep -av grep|wc -l); "
        "echo ---wld-log---; tail -8 /var/log/gl-run-wld.log 2>/dev/null", t=60)[0])

for wait in (45, 45):
    time.sleep(wait)
    print("\n== settle re-check ==")
    print(R("echo t-now: COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
            "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
            "195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
            "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); "
            "echo ---status---; ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|\"code\"|remain' | head -5; "
            "echo ---topo---; ubus call gl-mesh get_topology 2>&1 | head -24; "
            "echo ---sub-active---; grep -a 'subscription active' /var/log/gl-mesh 2>/dev/null | tail -4; "
            "echo ---i19-RX---; grep -ac 'RX' /var/log/i1905d.log 2>/dev/null; tail -4 /var/log/i1905d.log 2>/dev/null; "
            "cat /proc/loadavg", t=90)[0])

print("\nDONE-SETTLE (COM>0 + subscription active + initialized:true + get_topology = 195 join window)")
b.close()
