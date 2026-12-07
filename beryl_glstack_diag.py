"""Diagnose why GL gl-mesh/i1905d exit early on open line: AMX glue + daemons' real exit reason.
Read-mostly, foreground short runs, keep Beryl calm. No transfers."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=60, retry=1):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(6)

print("== [0] which daemons does the open base actually ship? (island vs open) ==")
print(run("ls -la /usr/sbin/i1905d /usr/sbin/gl-mesh /usr/bin/eco /usr/bin/amxrt; echo ---; "
          "file /usr/sbin/gl-mesh /usr/sbin/i1905d 2>/dev/null || head -c 16 /usr/sbin/gl-mesh | od -An -c | head -1", t=40)[:500])
print("i1905d is GL-LuaT bytecode? ", run("head -c 4 /usr/sbin/i1905d | od -An -c | head -1", t=30))

print("\n== [1] AMX runtime state (GL mesh's glue) ==")
print("amx procs:", run("ps | grep -aiE 'amx|wld|device-info|amxrt' | grep -av grep | head -6")[:400] or "(NO amx/wld running)")
print("amxrt binary:", run("ls -la /usr/bin/amxrt; /usr/bin/amxrt 2>&1 | head -3", t=40)[:300])
print("libamx present:", run("ls /usr/lib/libamx* 2>/dev/null | head -6 | tr '\\n' ' '", t=30)[:300] or "(none)")
print("/etc/amx tree:", run("ls /etc/amx/ 2>/dev/null | tr '\\n' ' '; echo; ls /etc/amx/wld 2>/dev/null | tr '\\n' ' '", t=30)[:300])

print("\n== [2] hostapd running? (mesh fronthaul needs it) ==")
print(run("ps | grep -a hostapd | grep -av grep | head -3; echo sockets:; ls /var/run/hostapd/ 2>/dev/null | tr '\\n' ' '", t=40)[:300] or "(no hostapd)")

print("\n== [3] run open-base gl-mesh FOREGROUND 25s, capture REAL exit + log ==")
run("pkill -f 'sbin/gl-mesh' 2>/dev/null; pkill -f 'i1905d' 2>/dev/null; sleep 2", t=30)
print("gl-mesh open-base direct (25s):")
print(run("timeout 25 /usr/bin/eco /usr/sbin/gl-mesh 2>&1 | head -40; echo RC=${PIPESTATUS[0]}", t=45)[:1500])
print("gl-mesh log now:", run("tail -20 /var/log/gl-mesh 2>/dev/null", t=30)[:800] or "(empty)")

print("\n== [4] run open-base i1905d FOREGROUND 15s ==")
print(run("timeout 15 /usr/bin/eco /usr/sbin/i1905d 2>&1 | head -30; echo RC=${PIPESTATUS[0]}", t=40)[:800])

print("\n== [5] does GL need a specific eco preload / lua module path that the open line lacks? ==")
print("island eco vs open eco same?", run("cmp -s /usr/bin/eco /opt/mtkmesh/island/usr/bin/eco && echo SAME || echo DIFFERENT", t=30))
print("gl/mesh lua present on open base?", run("ls /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -8 | tr '\\n' ' '", t=30)[:300] or "(NO gl/mesh lua on open base)")
print("gl/mesh lua in island?", run("ls /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | wc -l", t=30))

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-GLSTACK-DIAG (verdict: AMX-glue-missing vs lua-missing vs hostapd vs works)")
