"""READ-ONLY: list the last firewall @rule sections in full + any gl_wired_* named
sections, so we can surgically delete ONLY the empty garbage I created (the real
C mechanism is the helper's ip-rule + mangle, not UCI set_mark). Also confirm
BiglyBT-seed + AdGuard are untouched."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=45):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:200])

q("echo '## total @rule ##'; uci show firewall | grep -cE '^firewall\\.@rule'; echo '## every @rule index+name+target (spot empties) ##'; uci show firewall | grep -E '^firewall\\.@rule\\[[0-9]+\\]' | sed -E 's/^firewall.@rule\\[([0-9]+)\\]=.*/@rule[\\1]/' | tail -8", "rule index count")
q("for i in 101 102 103 104 105; do echo \"## @rule[$i] full options: ##\"; uci show firewall 2>/dev/null | grep \"^firewall.@rule\\[$i\\]\" ; echo; done", "last 5 @rule full content")
q("echo '## named gl_wired_* sections (should be garbage, no type=rule) ##'; uci show firewall | grep -iE 'gl_wired'; echo '## do they have type=rule? ##'; grep -nE \"gl_wired|config rule 'gl_wired\" /etc/config/firewall | head", "gl_wired named sections")
q("echo '## confirm BiglyBT-seed redirect + adguard rules intact (must NOT be deleted) ##'; grep -iE 'BiglyBT|adguard' /etc/config/firewall | head; echo '## count set_mark anywhere (expect 0 - confirms UCI marks not in use) ##'; grep -c 'set_mark' /etc/config/firewall", "intact-critical-rules check")

b.close()
print("\nDONE (read-only cleanup recon)")
