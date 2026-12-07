"""Finish island graft: install LD-isolated wrappers (literal paths, base64-push), start i1905d-i + gl-mesh-i, verify.
Island already at /opt/mtkmesh/island. Open apk's beerocks stays canonical; island's GL layer runs on top."""
import os, sys, time, base64
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=90, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(8)

PRE = ("package.path=\"/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;"
       "/opt/mtkmesh/island/usr/local/lib/lua/5.4/?/init.lua;\"..package.path\n"
       "package.cpath=\"/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;"
       "/opt/mtkmesh/island/usr/local/lib/lua/5.4/?/init.so;\"..package.cpath")

def wrap(script):
    return ("#!/bin/sh\n"
            "export LD_LIBRARY_PATH=/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/local/lib\n"
            "cd /opt/mtkmesh\n"
            "exec /opt/mtkmesh/island/usr/bin/eco -e '%s' /opt/mtkmesh/island/%s \"$@\"\n" % (PRE, script))

for name, script in (("i1905d-i", "usr/sbin/i1905d"), ("gl-mesh-i", "usr/sbin/gl-mesh")):
    b64 = base64.b64encode(wrap(script).encode()).decode()
    print("install /usr/local/bin/%s ->" % name,
          q("echo %s | base64 -d > /usr/local/bin/%s && chmod +x /usr/local/bin/%s && echo OK" % (b64, name, name), t=60)[:80])
    print("  shebang:", q("head -1 /usr/local/bin/%s" % name, t=30))

print("\n== [B] start i1905d (island) ==")
print(q("pkill -f 'i1905d' 2>/dev/null; pkill -f 'gl-mesh' 2>/dev/null; sleep 2; "
        "( /usr/local/bin/i1905d-i >>/var/log/island-i1905d.log 2>&1 & ); sleep 12; "
        "ps | grep -a i1905d | grep -av grep | head -3", t=120)[:300])
print("i1905d log:", q("tail -10 /var/log/island-i1905d.log 2>/dev/null")[:500] or "(empty)")

print("\n== [C] start gl-mesh (island) ==")
time.sleep(2)
print(q("( /usr/local/bin/gl-mesh-i >>/var/log/island-glmesh.log 2>&1 & ); sleep 20; "
        "ps | grep -a 'gl-mesh' | grep -av grep | head -3", t=150)[:300])
print("gl-mesh log:", q("tail -14 /var/log/island-glmesh.log 2>/dev/null")[:700] or "(empty)")
print("ubus gl-mesh status:", q("ubus call gl-mesh status 2>&1 | head -12")[:500])

print("\n== [D] both stacks coexist? ==")
print("beerocks (open apk):", q("ps | grep -a beerocks | grep -av grep | head -4")[:300] or "(down)")
print("i1905d+gl-mesh (island):", q("ps | grep -aE 'i1905d|gl-mesh' | grep -av grep | head -4")[:300] or "(down)")

print("\n== [E] Beryl health (must stay calm) ==")
print(q("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1")[:280])
print("\nDONE-GRAFT-2 (next: 195 OOB reset -> i1905 search -> adopt verify via ubus gl-mesh / web)")
