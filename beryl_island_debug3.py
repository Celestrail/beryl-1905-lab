"""debug3: UCI state + log files + proper subshell detach launch for island i1905d-i / gl-mesh-i."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=90, retry=1):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close()
            return (("OUT:"+(o or "").strip())+(" ERR:"+e.strip()[:200] if e and e.strip() else ""))
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(5)

print("== [1] GL UCI the island expects ==")
print(run("echo ---gl-mesh---; uci show gl-mesh 2>/dev/null; echo ---i1905d---; uci show i1905d 2>/dev/null | head; echo ---config-files---; ls /etc/config/ | tr '\\n' ' '", t=40)[:1200])

print("\n== [2] log files from earlier foreground runs ==")
print(run("ls -la /var/log/i1905d* /var/log/gl-mesh* 2>/dev/null; echo ---i1905d.log---; tail -12 /var/log/i1905d.log 2>/dev/null; echo ---glmesh.log---; tail -14 /var/log/gl-mesh 2>/dev/null /var/log/gl-mesh.log 2>/dev/null", t=40)[:1400])

print("\n== [3] launch i1905d-i via subshell detach (no nohup/setsid) ==")
print(run("pkill -f 'i1905d-i' 2>/dev/null; pkill -f 'mtkmesh/island/usr/sbin/i1905d' 2>/dev/null; sleep 1; "
          "( /usr/local/bin/i1905d-i >/var/log/island-i1905d.log 2>&1 </dev/null & ) ; sleep 3; echo launched", t=60)[:150])
time.sleep(15)
print("alive?", run("ps | grep -a 'mtkmesh/island/usr/sbin/i1905d' | grep -av grep | head -3", t=40)[:300])
print("i1905d log:", run("tail -10 /var/log/island-i1905d.log 2>/dev/null; tail -6 /var/log/i1905d.log 2>/dev/null")[:700] or "(empty)")

print("\n== [4] launch gl-mesh-i via subshell detach ==")
print(run("pkill -f 'gl-mesh-i' 2>/dev/null; pkill -f 'mtkmesh/island/usr/sbin/gl-mesh' 2>/dev/null; sleep 1; "
          "( /usr/local/bin/gl-mesh-i >/var/log/island-glmesh.log 2>&1 </dev/null & ) ; sleep 3; echo launched", t=60)[:150])
time.sleep(20)
print("alive?", run("ps | grep -a 'mtkmesh/island/usr/sbin/gl-mesh' | grep -av grep | head -3", t=40)[:300])
print("gl-mesh log:", run("tail -14 /var/log/island-glmesh.log 2>/dev/null")[:900] or "(empty)")
print("ubus gl-mesh status:", run("ubus call gl-mesh status 2>&1 | head -10", t=60)[:400])

print("\n== [5] i1905 ubus object? (i1905d provides it) ==")
print(run("ubus list 2>/dev/null | grep -aiE 'i1905|mesh|amx|prpl' | tr '\\n' ' '", t=40)[:300])

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-DEBUG3")
