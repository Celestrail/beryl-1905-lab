"""Robust AdGuard exemption via dns.allowed_clients (NOT the fragile persistent
client objects that fatal on load). Restore known-good, confirm serving, add
'192.168.8.221/32' to allowed_clients, restart with a hard 3053-listener gate +
auto-revert. .195 is left alone (mesh-session transient)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])
    return out

def serving():
    rc,out,err = b.run("netstat -lun 2>/dev/null | grep -q ':3053' && echo UP || (ss -uln 2>/dev/null | grep -q ':3053' && echo UP || echo DOWN)", timeout=30)
    return out.strip()

print("### 1) restore known-good + confirm 3053 serving (baseline must be UP before we touch it)")
q("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && echo 'known-good restored'; "
  "echo '## confirm persistent is [] AND allowed_clients line ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; grep -nE 'allowed_clients' /etc/AdGuardHome/config.yaml; "
  "/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option|ip6tables|ethernet_ttl' | tail -1; sleep 11", "restore known-good")
print("## 3053 status after baseline restore: ", serving())

print("\n### 2) add '192.168.8.221/32' to dns.allowed_clients (exempt the box ENTIRELY; non-fatal edit)")
q("if grep -q 'allowed_clients: \\[\\]' /etc/AdGuardHome/config.yaml; then "
  "sed -i 's#^  allowed_clients: \\[\\]$#  allowed_clients:\\n    - 192.168.8.221/32#' /etc/AdGuardHome/config.yaml && echo 'allowed_clients updated'; "
  "else echo '## allowed_clients not an empty list - dumping its current block to inspect ##'; grep -nA4 'allowed_clients' /etc/AdGuardHome/config.yaml; fi; "
  "echo '## resulting dns.allowed_clients block ##'; grep -nA4 'allowed_clients' /etc/AdGuardHome/config.yaml", "add .221 to allowed_clients")

print("\n### 3) restart with HARD 3053 gate + auto-revert (if not UP on 3053, revert to known-good)")
q("/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option|ip6tables|ethernet_ttl' | tail -1; sleep 12; "
  "if netstat -lun 2>/dev/null | grep -q ':3053' || ss -uln 2>/dev/null | grep -q ':3053'; then echo 'AGH UP on 3053 - exemption active, DNS fine'; "
  "else echo 'AGH NOT serving -> AUTO-REVERT'; cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml; /etc/init.d/adguardhome restart >/dev/null 2>&1; sleep 10; netstat -lun 2>/dev/null | grep -q ':3053' && echo 'reverted + AGH UP' || echo 'STILL DOWN - manual'; fi", "restart + hard gate", 120)

print("\n### 4) final: 3053 + serving + box in allowed_clients + .195 not touched + fatal check")
print("## 3053 status:", serving())
q("echo '## serving via AGH (baidu) ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; "
  "echo '## .221 in allowed_clients? ##'; grep -A3 'allowed_clients' /etc/AdGuardHome/config.yaml; "
  "echo '## .195 touched anywhere in AGH config? (should be 0) ##'; grep -c '192.168.8.195' /etc/AdGuardHome/config.yaml || echo 0; "
  "echo '## any AGH fatal recently? (expect none) ##'; logread -e 60 2>/dev/null | grep -i 'AdGuardHome' | grep -iE 'fatal' | tail -2 || echo 'no fatal'; "
  "echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'", "final verify")

b.close()
print("\nDONE. DNS must be UP on 3053 + baidu 200. Exemption = .221 in allowed_clients (whole box exempt). Manual revert: cp config.yaml.bak-mwanc config.yaml && /etc/init.d/adguardhome restart")
