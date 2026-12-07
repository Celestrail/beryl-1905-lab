"""Traced GL entry runs (clean command building, island eco for every stage)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=150, retry=1):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"
LD = "export LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I)

print("== [0] runners present? ==")
print(run("ls -la /tmp/_tr_glmesh.lua /tmp/_tr_i1905d.lua 2>&1 | head -3")[:200])

print("\n== [1] GL-MESH traced (45s cap) ==")
c1 = "%s; timeout 45 %s/usr/bin/eco -e \"$(cat /tmp/_tr_glmesh.lua)\"; echo RC=$?" % (LD, I)
print(run(c1, t=100)[:2000] or "(no output)")

print("\n== [2] I1905D traced (25s cap, island eco) ==")
c2 = "%s; timeout 25 %s/usr/bin/eco -e \"$(cat /tmp/_tr_i1905d.lua)\"; echo RC=$?" % (LD, I)
print(run(c2, t=60)[:1800] or "(no output)")

print("\n== [3] DEVINFO (amxrt) 15s ==")
print(run("timeout 15 /opt/mtkmesh/run-devinfo.sh; echo RC=$?", t=40)[:500])

print("\n== [4] post-state ==")
print("ubus objs:", run("ubus list 2>/dev/null | grep -aiE 'gl-mesh|i1905d' | tr '\\n' ' '")[:300] or "(none)")
print("uci i1905d:", run("uci show i1905d 2>/dev/null | head -6")[:300] or "(no i1905d uci)")
print("gl-mesh log:", run("ls -la /var/log/gl-mesh* 2>/dev/null; tail -8 /var/log/gl-mesh 2>/dev/null")[:400] or "(none)")
print("nft i1905:", run("nft list tables 2>/dev/null | grep -ai i1905 || echo none", t=40)[:150])

print("\n== [5] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-TRACED2")
