"""FIX AdGuard safely: (1) RESTORE known-good config + restart so DNS works NOW;
(2) confirm AGH up & answering; (3) apply CORRECT persistent-client schema via sed
(key = ip:, single durable .221/32 matching the C routing rule); (4) restart + confirm
AGH up (no fatal), client loaded, DNS answering."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

print("### 1) RESTORE known-good config + restart AGH (un-break DNS now)")
q("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && echo 'restored known-good'; /etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option' | tail -2; sleep 8; echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; echo '## clean start? (no fatal) ##'; logread -e 40 2>/dev/null | grep -iE 'AdGuardHome' | grep -iE 'starting|fatal|client storage' | tail -3", "restore + restart AGH")

print("\n### 2) baseline: AGH answering on 3053?")
q("echo '## 3053 listening? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; echo '## quick AGH-served lookup (system dns -> AGH) ##'; timeout 8 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done", "baseline AGH answering")

print("\n### 3) apply CORRECT persistent-client via sed (ip: key; only durable .221/32)")
q("cp /etc/AdGuardHome/config.yaml /etc/AdGuardHome/config.yaml.preC2 2>/dev/null; "
  "sed -i 's#^  persistent: \\[\\]$#  persistent:\\n    - ip: \"192.168.8.221/32\"\\n      name: \"StarHub-box-mother\"\\n      description: \"StarHub STB .221 - no ad-block, fibre egress (C)\"\\n      filtering_enabled: false\\n      safesearch_enabled: false\\n      blocked_services_disabled: false\\n      parental_enabled: false#' /etc/AdGuardHome/config.yaml "
  "&& echo 'sed replaced persistent block' && echo '--- clients block now ---' && sed -n '/^clients:/,/^log:/p' /etc/AdGuardHome/config.yaml", "write correct persistent client (ip key)")

print("\n### 4) restart AGH + confirm up (no fatal), client loaded, DNS answering")
q("/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option' | tail -2; sleep 9; "
  "echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; "
  "echo '## fatal? (should be empty) ##'; logread -e 60 2>/dev/null | grep -iE 'AdGuardHome' | grep -iE 'fatal|client storage' | tail -3 || echo 'no fatal'; "
  "echo '## 3053 listening? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## DNS answering via AGH? ##'; timeout 8 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; "
  "echo '## last AGH start lines ##'; logread -e 60 2>/dev/null | grep -iE 'AdGuardHome' | tail -4", "restart + verify AGH healthy", 120)

b.close()
print("\nDONE. Full revert: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && /etc/init.d/adguardhome restart")
