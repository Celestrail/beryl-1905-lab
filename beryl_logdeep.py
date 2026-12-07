"""Deep read of i1905d.log: is 193's 1905 security association established? Are AP ads flowing?
Any reject/error? And what is Beryl advertising as its 1905 root identity?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:2000] or "(empty)")
    print()

run("i1905d.log tail 40", "tail -40 /var/log/i1905d.log 2>/dev/null")

run("security/onboard/reject/error lines (all history)",
    "grep -iE 'secur|pin|pbc|onboard|reject|error|fail|denied|auth' /var/log/i1905d.log 2>/dev/null | tail -30")

run("AP advertisement + autoconfig types",
    "grep -oE 'type: 0x[0-9a-f]+ [A-Z_0-9]+' /var/log/i1905d.log 2>/dev/null | sort | uniq -c | sort -rn | head -25")

run("193-specific (ac8fa9) recent 40",
    "grep -i 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null | tail -40")

run("Beryl root-identity / mpc topology (what Beryl claims)",
    "grep -iE 'gateway|topology|root|self|announce' /var/log/i1905d.log 2>/dev/null | tail -15")

b.close()
print("DONE")
