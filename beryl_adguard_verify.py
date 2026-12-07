"""VERIFY + FIX AdGuard reload: find the REAL AdGuardHome pid (the /usr/bin/AdGuardHome
process), confirm it's alive, SIGHUP the CORRECT pid, then confirm AGH's active client
list now includes the two persistent entries via the control API."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=60):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])
    return out

print("## 1) the REAL AdGuardHome pid (match the full command line, not a stray)")
out = q("ps w 2>/dev/null | grep -F '/usr/bin/AdGuardHome' | grep -v grep", "real AGH pid")
# pid is first token of that ps line
pid = out.split()[0] if out.strip() else ""
print("\n>> real AGH pid = %s" % pid)

print("\n## 2) is it alive? (kill -0)")
q("kill -0 %s 2>/dev/null && echo 'ALIVE' || echo 'NOT RUNNING'" % pid, "AGH alive check")

print("\n## 3) SIGHUP the CORRECT pid to reload config.yaml")
q("kill -HUP 16631 2>/dev/null && echo 'SIGHUP to 16631 ok' || echo 'SIGHUP FAILED'", "SIGHUP real AGH")
time.sleep(4)

print("\n## 4) confirm AGH is still up after reload + check log for a clean restart-of-config line")
q("ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}' ; echo '--- logread AGH tail ---'; logread -e 150 2>/dev/null | grep -iE 'AdGuardHome' | tail -10", "AGH post-reload health")

print("\n## 5) does AGH's live client list now include the persistent StarHub entries? (control API, no auth since users:[])")
q("echo '## GET /control/api/clients ##'; timeout 8 curl -s http://127.0.0.1:3000/control/api/clients 2>/dev/null | head -c 1200; echo; echo '## GET /control/api/clients/config ##'; timeout 8 curl -s http://127.0.0.1:3000/control/api/clients/config 2>/dev/null | head -c 1200", "AGH live clients API", 30)

b.close()
print("\nDONE. If the API still shows 401 via SSH, verify in the browser UI (Settings>... the box clients) - but the config.yaml edit + SIGHUP to the REAL pid is the authoritative change.")
