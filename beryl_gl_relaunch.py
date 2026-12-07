"""Clean single gl-mesh relaunch now WLD publishes WiFi.* DM objects; confirm it passes the WiFiController
subscription and reaches initialized (the 195-adoption gate). Fix liveness check; capture launcher log.
[0] proper kill of gl-mesh (wrapper + eco, verify count 0); keep i1905d/wld/devinfo
[1] single setsid launch; +5s and +60s launcher log + logger tail
[2] liveness (FIXED): boot_glmesh proc count + gl-mesh ubus object present?
[3] WiFiController subscription SUCCESS lines + new state; wait-871 cleared?
[4] status initialized/onbd_code + get_topology + get_wpslist
[5] if exited: exact reason (launcher log + logger tail 30)
[6] crash guard (195 stays L2-blocked) + health
Beryl calm; NO wifi/hostapd reload (on uplink)."""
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

print("== [0] proper gl-mesh kill (wrapper + eco), verify 0; keep the others ==")
print(run("for p in $(ps | grep -aE 'run_glmesh|boot_glmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; "
          "sleep 2; echo glmesh-count=$(ps | grep -a 'boot_glmesh' | grep -av grep | wc -l); "
          "echo keep: i19=$(ps|grep -ac boot_i1905d) wld=$(ps|grep -ac boot_wld) amxrt=$(ps|grep -ac 'island/usr/bin/amxrt')", t=60)[:400])

print("\n== [1] single gl-mesh launch ==")
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 8; "
          "echo --launcher-8s--; cat /var/log/gl-mesh-run.log; echo --count--; ps | grep -a 'boot_glmesh' | grep -av grep | wc -l", t=60)[:900])

print("\n== [2] liveness + ubus object (FIXED check) ==")
print("gl-mesh proc count:", run("ps | grep -a 'boot_glmesh' | grep -av grep | wc -l", t=30))
print("gl-mesh ubus object:", run("ubus list 2>/dev/null | grep -ax 'gl-mesh' && echo PRESENT || echo ABSENT", t=30)[:80])

print("\n== [3] WiFiController sub + state ==")
print("subscription SUCCESS lines:", run("grep -aiE 'subscription.*activ|subscribe.*ok|WiFiController' /var/log/gl-mesh | tail -8", t=40)[:800])
print("last 15 logger lines:", run("tail -15 /var/log/gl-mesh", t=30)[:1200])

print("\n== [4] gl-mesh state ==")
st = run("ubus call gl-mesh status 2>&1", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "(obj absent?)", "| onbd code:", cod.group(1) if cod else "(none)")
print("status head:", (st or "(empty)")[:600])
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])
print("get_wpslist:", run("ubus call gl-mesh get_wpslist 2>&1 | head -12", t=40)[:400])

print("\n== [5] if exited: exact reason ==")
print("launcher log full:", run("cat /var/log/gl-mesh-run.log 2>/dev/null | tail -30", t=30)[:1200])
print("logger last 30:", run("tail -30 /var/log/gl-mesh 2>/dev/null", t=30)[:2200])

print("\n== [6] crash guard + health ==")
ba = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", ba, "(195 L2-blocked; expect 0 unless a new crash)")
print("gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:60])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56; echo i19=$(ps|grep -ac boot_i1905d) wld=$(ps|grep -ac boot_wld)", t=30)[:260])
print("\nDONE-GLRELAUNCH (gl-mesh UP + WiFiController sub OK + initialized:true + get_topology = UNBLOCK-195 WINDOW; else the exact new fatal named)")

