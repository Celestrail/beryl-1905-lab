"""Truth pass: plain-ps liveness (busybox ps has NO -o flag!), real exit codes via file redirect,
AMX socket inventory; then persistent devinfo+wld and verify X_PRPLWARE objects + gl-mesh resolution.
[0] what's ACTUALLY running now (plain ps) + AMX socket files
[1] FOREGROUND amxrt devinfo 12s (file capture, real RC)
[2] FOREGROUND wld (eco wld.lua) 15s (file capture, real RC)
[3] persistent devinfo + wld (setsid); 25s; plain-ps liveness + ubus X_PRPLWARE count + wld/devinfo log tails
[4] gl-mesh single-instance check; sub-error delta over 40s window; initialized / get_topology / onbd_code
[5] crash guard (bad-arg delta) + health
Keep 195 L2-blocked; short runs; Beryl calm."""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"

print("== [0] ACTUAL liveness (plain ps, NO -o) + AMX sockets ==")
print(run("ps | grep -aE 'amxrt|wld|boot_i1905d|boot_glmesh|eco /opt/mtkmesh|island' | grep -av grep | head -20", t=40)[:1400] or "(none)")
print("AMX socket files:", run("ls -la /var/run/ | grep -aiE 'amx' ; ls /tmp/ | grep -aiE 'amx' ; ls /dev/shm/ 2>/dev/null | grep -aiE 'amx'; echo done", t=40)[:400])
print("busybox ps -o support test:", run("ps -o pid 2>&1 | head -2", t=30)[:150])

print("\n== [1] FOREGROUND amxrt devinfo 12s (real RC, file capture) ==")
print(run("cd /; export LD_LIBRARY_PATH=%s; (timeout 12 %s/usr/bin/amxrt /etc/amx/device-info/device-info.odl >/tmp/_devf.log 2>&1; echo DEVF-RC=$? >/tmp/_devf.rc); cat /tmp/_devf.rc; "
          "echo --out--; head -25 /tmp/_devf.log; echo --alive-now--; ps | grep -a 'amxrt' | grep -av grep | head -3 || echo not-running-after-12s" % ("=" .join([FULLLD]) if False else FULLLD, I), t=60)[:1400])

print("\n== [2] FOREGROUND wld (eco wld.lua) 15s ==")
print(run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; "
          "PRE='package.path=\"%s/?.lua;%s/?/init.lua;\"..package.path; package.cpath=\"%s/?.so;%s/?/init.so;\"..package.cpath'; "
          "(timeout 15 %s/usr/bin/eco -e \"$PRE\" /etc/amx/wld/wld.lua >/tmp/_wldf.log 2>&1; echo WLD-RC=$? >/tmp/_wldf.rc); cat /tmp/_wldf.rc; "
          "echo --out--; head -30 /tmp/_wldf.log; echo --alive--; ps | grep -aE 'wld' | grep -av grep | head -3 || echo not-running"
          % (FULLLD, I + "/usr/local/lib/lua/5.4", I + "/usr/local/lib/lua/5.4", I + "/usr/local/lib/lua/5.4", I + "/usr/local/lib/lua/5.4", I), t=90)[:2200])

print("\n== [3] persistent devinfo + wld; objects? ==")
print(run("for p in $(ps | grep -aE 'run-devinfo|run-wld' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 15; "
          "setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 25; "
          "echo --devinfo-ps--; ps | grep -a 'amxrt' | grep -av grep | head -3 || echo DEVINFO-DEAD; "
          "echo --wld-ps--; ps | grep -a 'wld' | grep -av grep | head -4 || echo WLD-DEAD; "
          "echo --devlog--; tail -10 /var/log/gl-devinfo.log; echo --wldlog--; tail -20 /var/log/gl-wld.log; "
          "echo --objects--; n=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'); echo prplware-count=$n; ubus list 2>/dev/null | grep -ai 'X_PRPLWARE' | head -8", t=180)[:2600])

print("\n== [4] gl-mesh: single instance + subscription delta over 40s ==")
print("gl-mesh ps:", run("ps | grep -a 'boot_glmesh' | grep -av grep | head -3 || echo GL-DEAD-needs-start", t=30)[:300])
if "GL-DEAD" in run("ps | grep -a 'boot_glmesh' | grep -av grep | head -1 || echo GL-DEAD", t=30):
    print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 5; echo started", t=60)[:100])
b1 = int((run("tail -1000 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print(run("sleep 40", t=60)[:50])
b2 = int((run("tail -1000 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("sub-errors: tail-1000 count %s -> %s after 40s (0 growth = resolved)" % (b1, b2))
print("new-window non-sub errors:", run("tail -400 /var/log/gl-mesh | grep -av 'subscription activation' | grep -aiE 'err|warn' | tail -12", t=40)[:1200])
st = run("ubus call gl-mesh status 2>&1 | head -60", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -25", t=60)[:800])
print("enable_wps:", run("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3", t=90)[:250])

print("\n== [5] crash guard + health ==")
ba = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", ba, "(baseline 1 this session) | gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-TRUTH (devinfo+wld really up + prplware-count>0 + sub-errors frozen + initialized:true = JOIN WINDOW; else logs name the exact wld/devinfo failure)")

