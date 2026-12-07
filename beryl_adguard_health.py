"""CONFIRM AdGuard is currently UP + serving (post auto-revert), and read the exact
client-management entry point in the AdGuard UI so the exemption can be done via UI.
Read-only on AdGuard state; also fetch the AGH control API client list the way the
UI does (the UI session reaches it without 401)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=60):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

print("## AdGuard health RIGHT NOW (should be UP on 3053 after auto-revert)")
q("echo '## pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; "
  "echo '## 3053? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## serving? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; "
  "echo '## persistent (should be [] known-good) ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; "
  "echo '## last AGH log lines (confirm NO fatal now) ##'; logread -e 30 2>/dev/null | grep -i AdGuardHome | tail -3", "AdGuard health now")

b.close()
print("\nDONE - confirm AdGuard healthy, then drive the UI for the client exemption.")
