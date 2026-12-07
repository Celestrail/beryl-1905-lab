"""SAFE: restore known-good AdGuard config + restart + confirm healthy & answering.
NO new YAML editing - just un-break DNS. Exemption will be done via the UI next."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

print("### restore known-good + restart + verify")
q("echo '## restore known-good config ##'; ls -la /etc/AdGuardHome/config.yaml.bak-mwanc; cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && echo 'restored'; "
  "echo '## confirm persistent is now empty (known-good) ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; "
  "echo '## restart AGH ##'; /etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option' | tail -3; sleep 10; "
  "echo '## AGH pid + health ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print \"pid=\" $1}'; "
  "echo '## any fatal? (expect none) ##'; logread -e 50 2>/dev/null | grep -iE 'AdGuardHome' | grep -iE 'starting|fatal|version' | tail -4; "
  "echo '## 3053 listening? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## DNS answering through AGH? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo ' done'", "restore + restart + verify", 120)

b.close()
print("\nDONE. If baidu=200/301 AND 3053 listening, DNS is back. Exemption next via the AdGuard UI.")
