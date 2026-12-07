"""AMX server (amxrt) bring-up diagnostic: confirm the shared AMX/ubus server is actually up before WLD can register.
[0] dedupe ALL GL instances
[1] FOREGROUND amxrt device-info.odl (15s, capture real output + exit)
[2] start amxrt devinfo PERSISTENT (setsid), confirm amxrt proc + its log
[3] amx-cli -s status / -s list-objects (env LD fixed) -> is the AMX server serving?
[4] start wld persistent; its log; do X_PRPLWARE-COM_* objects appear on ubus now?
[5] start i1905d + gl-mesh; do gl-mesh wifi-ctrl subscription errors STOP? initialized? get_topology?
[6] crash guard + health + what's the exact remaining gap
Diagnose the AMX-server layer; Beryl stays calm; 195 L2-blocked."""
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
            time.sleep(8)

FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
AMX = I + "/usr/bin/amxrt"
WLDLUA = I + "/usr/bin/eco"

print("== [0] dedupe ALL GL instances ==")
KILL = ("for p in $(ps | grep -aE 'boot_[gi]|run-devinfo|run-wld|amxrt|/usr/bin/eco /opt/mtkmesh|island/usr/bin' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; "
        "sleep 2; ps | grep -aE 'amxrt|run-devinfo|run-wld|boot_' | grep -av grep | head || echo ALL-KILLED")
print(run(KILL, t=60)[:400])
print("195 blocked:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:60])

print("\n== [1] FOREGROUND amxrt device-info.odl (15s, real output) ==")
print(run("%s; cd /; %s timeout 15 %s /etc/amx/device-info/device-info.odl 2>&1 | head -40; echo RC=$?" % ("export LD_LIBRARY_PATH=%s" % FULLLD, "setsid", AMX), t=60)[:2000])

print("\n== [2] amxrt devinfo PERSISTENT; confirm proc + log ==")
print(run("setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 12; "
          "echo --proc--; ps | grep -aE 'amxrt|device-info' | grep -av grep | head -4 || echo DEAD; "
          "echo --log--; tail -20 /var/log/gl-devinfo.log", t=60)[:1400])

print("\n== [3] amx-cli: is the AMX server serving? list objects ==")
print("status:", run("%s %s/usr/bin/amx-cli -s status 2>&1 | tail -30" % ("env LD_LIBRARY_PATH="+FULLLD, I), t=60)[:1200])
print("objects:", run("%s %s/usr/bin/amx-cli -s list-objects 2>&1 | tail -40" % ("env LD_LIBRARY_PATH="+FULLLD, I), t=60)[:1200])
print("ubus X_PRPLWARE count:", run("ubus list 2>/dev/null | grep -aiX 'X_PRPLWARE-COM' | wc -l; ubus list 2>/dev/null | grep -aiE 'prplware' | head", t=40)[:300])

print("\n== [4] wld persistent; WiFiController objects? ==")
print(run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 30; "
          "echo --proc--; ps | grep -aE 'wld' | grep -av grep | head -4 || echo DEAD; "
          "echo --wldlog--; tail -30 /var/log/gl-wld.log; "
          "echo --objects--; ubus list 2>/dev/null | grep -aiE 'X_PRPLWARE-COM_WiFiController|prplware' | head", t=120)[:2000])

print("\n== [5] i1905d + gl-mesh; do subs stop? init? topology? ==")
print(run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 20; "
          "ps | grep -a 'boot_i1905d' | grep -av grep | head -2 || echo I19-DEAD", t=90)[:400])
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --gl--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD; "
          "echo --new-sub-errs--; tail -200 /var/log/gl-mesh | grep -ac 'subscription activation failed' || echo 0; "
          "echo --other-errs--; tail -200 /var/log/gl-mesh | grep -av 'subscription activation' | grep -aiE 'err|fail' | tail -15; "
          "tail -12 /var/log/gl-mesh", t=200)[:2600])
st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
print("initialized:", ini.group(1) if ini else "?", "| topology:", run("ubus call gl-mesh get_topology 2>&1 | head -20", t=60)[:500])

print("\n== [6] crash guard + health ==")
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0",
      "| eco/amxrt procs:", run("ps | grep -acE 'eco|amxrt' ", t=30)[:20])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; echo load=$(cat /proc/loadavg)", t=30)[:240])
print("\nDONE-AMXSVC (amxrt server up + X_PRPLWARE objects + gl-mesh subs clean + initialized = JOIN WINDOW; else the exact next named gap)")

