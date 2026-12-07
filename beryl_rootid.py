"""Ground-truth values for 193's onboarding form (root serial + root MAC = Beryl):
 - Beryl GL.iNet device serial (/etc/information + uci system)
 - Beryl's i1905 root-claim source MAC (from i1905d TX lines)
 - what serial Beryl itself advertises in BSGS/VENDOR 1905 frames (if any hex dumps)
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
for n, c in [
    ("GL /etc/information", "cat /etc/information 2>/dev/null || echo '(no /etc/information)'"),
    ("uci system board", "uci show system 2>/dev/null | head -8"),
    ("i1905d TX root-claim MACs", "grep -a 'TX src' /var/log/i1905d.log | tail -6"),
    ("i1905d VENDOR frames (BSGS)", "grep -a 'VENDOR' /var/log/i1905d.log | tail -6"),
    ("i1905d hex dumps w/ 0b001a/0b0197", "grep -an '0b001a\\|0b0197' /var/log/i1905d.log | tail -4"),
]:
    rc, out, err = b.run(c, timeout=25)
    print("==== %s ====" % n)
    print(out.strip() or "(empty)")
    print()
b.close()
print("DONE")
