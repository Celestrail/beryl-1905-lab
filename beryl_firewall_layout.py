"""READ-ONLY: read /etc/config/firewall section boundaries to find empty/garbage
'config rule' sections I added (to delete surgically). Confirm BiglyBT + adguard
redirects untouched. Count exact anonymous @rule instances."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=45):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:200])

q("echo '## ALL config-rule section headers in order (line: header) ##'; grep -nE '^config (rule|redirect)' /etc/config/firewall", "all rule/redirect section headers")
q("echo '## any EMPTY config rule (header immediately followed by another header, i.e. 0 options)? ##'; awk 'NR>1 && /^config/ && prev ~ /^config/ && prevn {print \"EMPTY at line \" NR-0 \": \" prev} /^config/{prev=$0} {prevn=NR}' /etc/config/firewall | head; echo '--- simpler: print each config rule header and whether next line is also config (empty) ---'; grep -nE '^config ' /etc/config/firewall | awk -F: '{print $1\" \"$2\" \"$3\" \"$4}' | head -140", "empty section detection")
q("echo '## the LAST 10 config sections (names) in firewall ##'; grep -E '^config ' /etc/config/firewall | tail -10; echo '## named gl_wired sections on disk? ##'; grep -nE \"gl_wired\" /etc/config/firewall || echo 'none on disk'", "last sections + gl_wired on disk")
q("echo '## BiglyBT-seed redirect (must stay) ##'; grep -n -A8 \"config redirect\" /etc/config/firewall | head -20; echo '## any adguard-related firewall rule/redirect ##'; grep -niE 'adguard|3053' /etc/config/firewall || echo 'none'", "protect-critical check")

b.close()
print("\nDONE (read-only firewall section layout)")
