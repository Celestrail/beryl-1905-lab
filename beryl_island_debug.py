"""Debug: capture WHY island i1905d-i / gl-mesh-i exit instantly (empty logs).
Run wrapper foreground (short timeout) -> capture stdout/stderr; run island eco on i1905d directly.
No long churn."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=40, retry=1):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close()
            return (("OUT:"+(o or "").strip()) + ((" ERR:"+e.strip()[:300]) if e and e.strip() else ""))
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(5)

print("== i1905d-i foreground (10s cap) ==")
print(run("timeout 10 /usr/local/bin/i1905d-i 2>&1 | head -40", t=30))

print("\n== gl-mesh-i foreground (10s cap) ==")
print(run("timeout 10 /usr/local/bin/gl-mesh-i 2>&1 | head -40", t=30))

print("\n== island eco sanity: does it even run? ==")
print(run("timeout 8 /opt/mtkmesh/island/usr/bin/eco -e 'print(\"ECO-OK\", _VERSION)' 2>&1 | head -10", t=30))

print("\n== island i1905d first lines (is it a lua script w/ shebang?) ==")
print(run("head -c 200 /opt/mtkmesh/island/usr/sbin/i1905d; echo; echo ---; head -c 200 /opt/mtkmesh/island/usr/sbin/gl-mesh", t=30))

print("\n== does i1905d need a config/env it lacks? check its shebang+deps ==")
print(run("grep -aiE 'require|config|/etc|ubus|amx' /opt/mtkmesh/island/usr/sbin/i1905d | head -12", t=30))

print("\n== Beryl health (must stay calm) ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-DEBUG")
