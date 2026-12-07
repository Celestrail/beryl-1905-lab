"""Robust: probe base64/printf, install island wrappers via a here-doc through an ssh exec channel
(write file bytes directly, no base64/printf needed), start i1905d-i + gl-mesh-i, verify + health."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST="192.168.8.1"; USER="root"; GLPW=os.environ.get("GLPW","__GLPW__")

PRE = ("package.path=\"/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;"
       "/opt/mtkmesh/island/usr/local/lib/lua/5.4/?/init.lua;\"..package.path; "
       "package.cpath=\"/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;"
       "/opt/mtkmesh/island/usr/local/lib/lua/5.4/?/init.so;\"..package.cpath")
def wrap(script):
    return ("#!/bin/sh\n"
            "export LD_LIBRARY_PATH=/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/local/lib\n"
            "cd /opt/mtkmesh\n"
            "exec /opt/mtkmesh/island/usr/bin/eco -e '%s' /opt/mtkmesh/island/%s \"$@\"\n" % (PRE, script))

def run(c, t=90, retry=2):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(8)

print("== [0] probe ==")
print("base64:", run("command -v base64 || echo NONE", t=30))
print("island eco:", run("ls -la /opt/mtkmesh/island/usr/bin/eco 2>/dev/null | head -1", t=30))

# push wrapper bytes directly over an exec channel stdin (reliable, no base64 dep)
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
_c, _o, _e = c.exec_command("ls -ld /usr/local/bin 2>&1; mkdir -p /usr/local/bin && echo MKDIR-OK", timeout=30)
print("dir check:", _o.read().decode(errors='replace').strip(), _e.read().decode(errors='replace').strip()[:80])
for name, script in (("i1905d-i","usr/sbin/i1905d"),("gl-mesh-i","usr/sbin/gl-mesh")):
    data = wrap(script).encode()
    tfp, _stdout, _stderr = c.exec_command("cat > /usr/local/bin/%s; echo CAT-RC=$?" % name, timeout=60)
    tfp.write(data)
    tfp.channel.shutdown_write()
    rc = _stdout.read().decode(errors='replace').strip()
    print("wrote /usr/local/bin/%s (%d bytes) -> %s" % (name, len(data), rc))
    print("  verify:", c.exec_command("wc -c /usr/local/bin/%s 2>&1; head -1 /usr/local/bin/%s 2>&1" % (name,name), timeout=30)[1].read().decode(errors='replace').strip())
print("verify:", run("head -1 /usr/local/bin/i1905d-i; head -1 /usr/local/bin/gl-mesh-i; wc -c /usr/local/bin/i1905d-i /usr/local/bin/gl-mesh-i", t=40))
c.close()

print("\n== [1] start i1905d-i ==")
print(run("ps | grep -a 'island' | grep -av grep | awk '{print $1}' | xargs -r kill 2>/dev/null; sleep 2; "
          "setsid /usr/local/bin/i1905d-i >>/var/log/island-i1905d.log 2>&1 &  sleep 15; "
          "ps | grep -a 'i1905d' | grep -av 'grep\\|ash\\|setsid' | head -4", t=120)[:400])
print("log:", run("tail -12 /var/log/island-i1905d.log 2>/dev/null")[:600] or "(empty)")

print("\n== [2] start gl-mesh-i ==")
time.sleep(2)
print(run("setsid /usr/local/bin/gl-mesh-i >>/var/log/island-glmesh.log 2>&1 &  sleep 25; "
          "ps | grep -a 'gl-mesh' | grep -av 'grep\\|ash\\|setsid' | head -4", t=150)[:400])
print("log:", run("tail -16 /var/log/island-glmesh.log 2>/dev/null")[:800] or "(empty)")
print("ubus gl-mesh status:", run("ubus call gl-mesh status 2>&1 | head -14")[:500])

print("\n== [3] coexist + health ==")
print("beerocks(open):", run("ps | grep -a beerocks | grep -av grep | head -3")[:300] or "(down)")
print("island procs:", run("ps | grep -aE 'i1905d|gl-mesh' | grep -av grep | head -6")[:400] or "(none)")
print("health:", run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56")[:280])
print("\nDONE-GRAFT-3")

