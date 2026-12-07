"""Decisive: is island i1905d-i actually working (exit code + stays alive when detached), or userland-broken?
- foreground run w/ FULL stderr capture + exit code (20s)
- detached launch via nohup+setsid (fully detached from SSH) then re-SSH and check alive
Same for gl-mesh-i. Report which case it is. Keep Beryl calm."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=60, retry=1):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close()
            return (("OUT:"+(o or "").strip())+(" ERR:"+e.strip()[:200] if e and e.strip() else ""))
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(5)

print("== [1] i1905d-i foreground, FULL stderr + exit code (20s) ==")
r = run("timeout 20 /usr/local/bin/i1905d-i; echo EXITCODE=$?", t=40)
print(r[:1500])

print("\n== [2] gl-mesh-i foreground, FULL stderr + exit code (20s) ==")
r = run("timeout 20 /usr/local/bin/gl-mesh-i; echo EXITCODE=$?", t=40)
print(r[:1500])

print("\n== [3] is GL ubus/amx runtime present on open base? (i1905d needs it) ==")
print(run("ls /usr/lib/amx* /usr/lib/amxc* 2>/dev/null | head; echo ---UBUS---; which ubusd ubus; echo ---AMXRT---; ls /opt/mtkmesh/island/usr/bin/amx* 2>/dev/null | head", t=40)[:400])

print("\n== [4] DETACHED launch (survives SSH close) + re-verify ==")
run("pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; pkill -f i1905d 2>/dev/null; sleep 2", t=30)
# fully-detached: nohup + setsid + disown-style, redirect to file, return immediately
run("nohup setsid /usr/local/bin/i1905d-i >/var/log/island-i1905d.log 2>&1 </dev/null & echo launched-i1905d", t=30)
time.sleep(12)
print("after 12s, i1905d alive?", run("ps | grep -a 'mtkmesh/island/usr/sbin/i1905d' | grep -av grep | head -2; echo logtail:; tail -6 /var/log/island-i1905d.log 2>/dev/null", t=40)[:400])
run("nohup setsid /usr/local/bin/gl-mesh-i >/var/log/island-glmesh.log 2>&1 </dev/null & echo launched-glmesh", t=30)
time.sleep(18)
print("after 18s, gl-mesh alive?", run("ps | grep -a 'mtkmesh/island/usr/sbin/gl-mesh' | grep -av grep | head -2; echo logtail:; tail -8 /var/log/island-glmesh.log 2>/dev/null", t=40)[:600])
print("ubus gl-mesh status:", run("ubus call gl-mesh status 2>&1 | head -6", t=40)[:300])

print("\n== [5] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-DEBUG2 (verdict: ALIVE-and-detach-fix vs USERLAND-BROKEN)")
