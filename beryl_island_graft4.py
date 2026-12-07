"""chmod +x wrappers AND island ELFs (7z stripped exec bits), stop open beerocks, start island i1905d + gl-mesh, verify."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=90, retry=2):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(8)

print("== [0] restore exec bits (wrappers + island ELFs) ==")
print(run("chmod +x /usr/local/bin/i1905d-i /usr/local/bin/gl-mesh-i 2>/dev/null; "
          "find /opt/mtkmesh/island -type f \\( -name '*.so' -o -name '*.so.*' \\) -exec chmod +x {} + 2>/dev/null; "
          "chmod +x /opt/mtkmesh/island/usr/bin/eco /opt/mtkmesh/island/usr/sbin/i1905d /opt/mtkmesh/island/usr/sbin/gl-mesh 2>/dev/null; "
          "ls -la /usr/local/bin/i1905d-i /usr/local/bin/gl-mesh-i; "
          "ls -la /opt/mtkmesh/island/usr/bin/eco /opt/mtkmesh/island/usr/sbin/i1905d /opt/mtkmesh/island/usr/sbin/gl-mesh", t=90)[:500])

print("\n== [0b] stop open beerocks (avoid double-controller) ==")
print(run("/etc/init.d/prplmesh stop 2>&1 | head -2; pkill -f beerocks_controller; pkill -f ieee1905_transport; sleep 3; "
          "ps | grep -aE 'beerocks|ieee1905_transport' | grep -av grep | head -3", t=60)[:200])

print("\n== [1] start i1905d-i ==")
print(run("pkill -f i1905d 2>/dev/null; sleep 2; "
          "setsid /usr/local/bin/i1905d-i >/var/log/island-i1905d.log 2>&1 & sleep 15; "
          "ps | grep -a i1905d | grep -av 'grep\\|ash\\|setsid' | head -4", t=120)[:400])
print("log:", run("tail -12 /var/log/island-i1905d.log 2>/dev/null")[:600] or "(empty)")

print("\n== [2] start gl-mesh-i ==")
time.sleep(2)
print(run("setsid /usr/local/bin/gl-mesh-i >/var/log/island-glmesh.log 2>&1 & sleep 25; "
          "ps | grep -a 'gl-mesh' | grep -av 'grep\\|ash\\|setsid' | head -4", t=150)[:400])
print("log:", run("tail -18 /var/log/island-glmesh.log 2>/dev/null")[:900] or "(empty)")
print("ubus gl-mesh status:", run("ubus call gl-mesh status 2>&1 | head -14")[:500])

print("\n== [3] coexist + health ==")
print("island procs:", run("ps | grep -aE 'i1905d|gl-mesh|beerocks' | grep -av grep | head -6")[:400] or "(none)")
print("health:", run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56")[:280])
print("\nDONE-GRAFT-4")
