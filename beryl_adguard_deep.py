"""READ-ONLY: pull AdGuard's full config (clients + log sections), find the query
log, and capture the EXACT client IP that queried the StarHub domains (ground truth
for the box). This is what the UI's Clients page shows."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("### 1) AdGuard full config: log section + clients section + blocklists")
q("echo '## log section ##'; sed -n '/^log:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; echo '## clients section ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; echo '## all blocklist / filter entries ##'; grep -nE 'filter|blocklist|url' /etc/AdGuardHome/config.yaml | head -30", "AdGuard log + clients + filters config")

print("\n### 2) locate + grep the AdGuard QUERY LOG for the StarHub domains -> the client IP")
q("echo '## candidate log files ##'; find /etc/AdGuardHome /var/log /tmp -maxdepth 3 -iname '*querylog*' -o -iname '*AdGuardHome*log*' 2>/dev/null | head; echo '## grep starhub/mediacorp/sh-ifs in any AGH log (with the query line) ##'; grep -ahriE 'starhubgo|mediacorp|sh-ifs' /etc/AdGuardHome /var/log /tmp 2>/dev/null | grep -iE 'query|dns|starhub|mediacorp' | head -25", "query log -> box client IP", 90)

print("\n### 3) if querylog off, check the auto-learned 'clients' state AdGuard persists (per-client config)")
q("echo '## grep clients: block fully + any per-client filtering_enabled ##'; grep -nA6 'clients:' /etc/AdGuardHome/config.yaml | head -40; echo '## any .auto-learning or client db ##'; find /etc/AdGuardHome -maxdepth 3 -iname '*client*' 2>/dev/null; echo '## AGH version + how it auto-learns clients ##'; grep -nE 'auto_learning|clients_|learning' /etc/AdGuardHome/config.yaml | head", "AdGuard persisted clients state")

b.close()
print("\nDONE (read-only AdGuard deep recon)")
