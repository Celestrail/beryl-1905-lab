"""beryl_gl_wldsup.py - make run-wld.sh a respawn supervisor (reversible), restart the
ordered chain under it, then observe: COM objects persist, gl-mesh subscription stays
active, initialized, topology. 195 L2-blocked the whole time.
Reversible: run-wld.sh.bak kept; double-AMX-host avoided by killing amxrt first.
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

print("== [0] guard + current amxrt count ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "amxrt=$(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | wc -l)", t=40)[0])
print("boot_wld.lua head: " + R("head -3 /opt/mtkmesh/boot_wld.lua", t=30)[0].strip().replace("\n", " | ")[:200])

SUP = ("#!/bin/sh\ncd /\n"
       "export PATH=/opt/mtkmesh/bin:$PATH\n"
       "export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib\n"
       "export PRPLMESH_DIR=/opt/prplmesh\n"
       "echo \"[WLD-SUP] supervisor started $(date 2>/dev/null)\" >>/var/log/gl-wldsup.log 2>/dev/null\n"
       "while :; do\n"
       "  /usr/bin/eco /opt/mtkmesh/boot_wld.lua\n"
       "  echo \"[WLD-SUP] wld exited - respawn in 4s\" >>/var/log/gl-wldsup.log 2>/dev/null\n"
       "  sleep 4\n"
       "done\n")

print("\n== [1] write supervised run-wld.sh (backup first) ==")
print(R("cp -a /opt/mtkmesh/run-wld.sh /opt/mtkmesh/run-wld.sh.bak && echo backed-up", t=30)[0])
if b.client is None:
    b.connect()
c = b.client
s, o, e = c.exec_command("cat > /opt/mtkmesh/run-wld.sh", timeout=40)
s.write(SUP.encode()); s.flush(); s.channel.shutdown_write()
print("write rc=", o.channel.recv_exit_status())
print(R("echo sup-lines=$(wc -l < /opt/mtkmesh/run-wld.sh); cat /opt/mtkmesh/run-wld.sh", t=30)[0])

print("\n== [2] kill ALL GL instances to zero (incl. amxrt) ==")
for pid in (pids("boot_glmesh") + pids("boot_i1905d") + pids("boot_wld") + pids("island/usr/bin/amxrt")):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; pkill -9 -f 'opt/mtkmesh/island/usr/sbin' 2>/dev/null; "
  "pkill -9 -f 'opt/mtkmesh/island/usr/bin/amxrt' 2>/dev/null", t=20)
time.sleep(4)
print("zeroed:", {k: pids(k) for k in ("boot_glmesh", "boot_i1905d", "boot_wld")})

print("\n== [3] ordered start: devinfo -> wld(SUPERVISED) -> i1905d -> glmesh ==")
for cmd in ("setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-i1905d.sh >>/var/log/gl-run-i1905d.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &"):
    R(cmd, t=20); time.sleep(7)
print("pids:", {k: pids(k) for k in ("boot_glmesh", "boot_i1905d", "boot_wld")})

print("\n== [4] observe 120s: COM persists + sub active + initialized ==")
for i in range(12):
    time.sleep(10)
    out,_ = R("echo t+%d COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
              "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
              "wld=$(ps|grep boot_wld|grep -av grep|wc -l) gl=$(ps|grep boot_glmesh|grep -av grep|wc -l); "
              "ubus call gl-mesh status 2>/dev/null | grep -aE '\"initialized\"|onbd_code' | head -2; "
              "grep -a 'subscription active' /var/log/gl-mesh 2>/dev/null | tail -1; "
              "tail -1 /var/log/gl-wldsup.log 2>/dev/null" % ((i+1)*10), t=40)
    print(out.strip().replace("\n", " | "))

print("\n== [5] final verdict + guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); "
        "echo ---topo---; ubus call gl-mesh get_topology 2>&1 | head -24; "
        "cat /proc/loadavg; free | head -2 | cut -c1-56", t=90)[0])
print("\nDONE-WLDSUP (COM persists + sub active + initialized:true = 195 join window; else rollback: cp run-wld.sh.bak run-wld.sh)")
b.close()
