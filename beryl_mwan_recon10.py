"""READ-ONLY recon 10: full UCI of the BiglyBT-seed redirect + full schema of one
existing firewall rule (to copy exact option names for a MARK rule)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("uci show firewall | grep -iE 'redirect' | head -30", "all redirect sections (BiglyBT-seed)")
q("echo '--- full dump of the BiglyBT-seed section ---'; grep -B2 -A12 'BiglyBT' /etc/config/firewall 2>/dev/null", "BiglyBT-seed full config")
q("echo '## full option set of firewall.@rule[13] (a REJECT example) ##'; grep -A15 \"config rule\" /etc/config/firewall | head -40", "rule schema examples")
q("echo '## which UCI options does this fw4 build accept? (strings on fw4) ##'; timeout 10 strings /sbin/fw4 | grep -iE '^(set_mark|set_xmark|src_ip|dest_port|family|chain|direction|target|dest_port|src_port|limit_rate|name)$' | sort -u | head -30", "fw4 option vocabulary")

b.close()
print("\nDONE (read-only recon 10)")
