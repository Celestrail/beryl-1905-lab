"""beryl_gl_keepalive.py - make WLD respawn-supervised so the ODL-injected COM objects
persist; then confirm gl-mesh locks its subscription and reaches initialized. 195 L2-blocked.
Reversible (stop the wrappers at the end if it stays clean).
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] write a respawn wrapper for WLD (keeps COM objects alive) ==")
wsup = ("#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n"
        "export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib\n"
        "export PRPLMESH_DIR=/opt/prplmesh\n"
        "while :; do\n"
        "  /usr/bin/eco /opt/mtkmesh/boot_wld.lua\n"
        "  echo \"[WLD-SUP] wld exit, respawn in 4s\" >>/var/log/gl-wldsup.log\n"
        "  sleep 4\n"
        "done\n")
open(os.path.join(os.getcwd(), "_wldsup.sh"), "w").write(wsup)
# ship via b64
import base64
blob = base64.b64encode(wsup.encode()).decode()
out,_ = R("echo " + blob + " | base64 -d > /opt/mtkmesh/run_wldsup.sh 2>/dev/null; "
          "[ -f /opt/mtkmesh/run_wldsup.sh ] || echo " + blob + " | tr -d '\\n' > /opt/mtkmesh/_wls.b64; echo rc=$?", t=40)
# busybox base64 may be absent; fall back to printf
if "rc=0" not in out or "cannot" in out:
    out,_ = R("printf '%s' " + repr(wsup) + " > /opt/mtkmesh/run_wldsup.sh; wc -c < /opt/mtkmesh/run_wldsup.sh", t=40)
print("wldsup written:", out.strip())

print("\n== [1] kill all GL instances to zero ==")
for pid in (pids("boot_glmesh")+pids("boot_i1905d")+pids("boot_wld")+pids("island/usr/bin/amxrt")):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; pkill -9 -f 'island/usr/sbin' 2>/dev/null", t=20)
time.sleep(3)
print("zeroed:", {k: pids(k) for k in ("boot_glmesh","boot_i1905d","boot_wld")})

print("\n== [2] ordered start: devinfo(amxrt) -> wld-SUPERVISED -> i1905d -> glmesh ==")
for cmd in (
    "setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &",
    "setsid sh /opt/mtkmesh/run_wldsup.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &",
    "setsid sh /opt/mtkmesh/run-i1905d.sh >>/var/log/gl-run-i1905d.log 2>&1 </dev/null &",
    "setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &",
):
    R(cmd, t=20); time.sleep(6)
print("launched. pids:", {k: pids(k) for k in ("boot_glmesh","boot_i1905d","boot_wld")})

print("\n== [3] observe 90s: COM objects persist + gl-mesh init ==")
for i in range(9):
    time.sleep(10)
    out,_ = R("echo t+%d: COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
               "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
               "wld=$(ps|grep boot_wld|grep -av grep|wc -l) "
               "gl=$(ps|grep boot_glmesh|grep -av grep|wc -l); "
               "ubus call gl-mesh status 2>/dev/null | grep -aE 'initialized|onbd_code' | head -2; "
               "grep -a 'subscription active' /var/log/gl-mesh 2>/dev/null | tail -1" % ((i+1)*10), t=40)
    print(out.strip().replace("\n"," | "))

print("\n== [4] final verdict + guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); "
        "echo ---topo---; ubus call gl-mesh get_topology 2>&1 | head -20; "
        "cat /proc/loadavg; free | head -2 | cut -c1-56", t=90)[0])
print("\nDONE-KEEPALIVE (COM persists + subscription active + initialized:true = 195 join window)")
b.close()
