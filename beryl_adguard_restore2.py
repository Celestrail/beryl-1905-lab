"""URGENT: restore AdGuard to known-good + confirm it's serving DNS again.
Then (separately) confirm the exact persistent-client schema this build wants:
read AGH 0.107.73's client config struct via strings, so the next YAML edit is
guaranteed valid (needs 'id' + what else?)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

print("### 1) RESTORE known-good + restart + verify serving")
q("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && echo 'known-good restored'; "
  "echo '## persistent block now (should be []) ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; "
  "/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option|ip6tables|ethernet_ttl' | tail -2; sleep 9; "
  "echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; "
  "echo '## fatal? (expect empty) ##'; logread -e 40 2>/dev/null | grep -i 'AdGuardHome' | grep -iE 'fatal' | tail -2; "
  "echo '## 3053? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## serving? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done", "restore + verify serving")

print("\n### 2) discover the EXACT client schema 0.107.73 wants (json/yaml field names) via strings")
q("echo '## client config field tags ##'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -E '^id$|^name$|^description$|^ip$' | sort | uniq -c | head; echo '---'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -oE '(filtering_enabled|parental_enabled|safesearch_enabled|blocked_services_disabled|upstream_mode|filtering_mode|safesearch.*|upstream_dns.*|ip_mask)' | sort | uniq -c | sort -rn | head -20; echo '## how the fatal text is composed ##'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -iE 'id required|adding client|client storage' | head -5", "discover client schema", 90)

b.close()
print("\nDONE. AdGuard back on known-good. Exemption will be done via the UI (or a YAML matching the discovered schema).")
