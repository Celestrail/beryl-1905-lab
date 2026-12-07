"""READ-ONLY: (1) current firewall UCI state for my added MARK rules + stray empties;
(2) confirm the helper's live routing is the effective mechanism. Nothing destructive."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:200])

print("### 1) what did I actually add to firewall UCI? (find my rule sections + any empties)")
q("echo '## total @rule sections ##'; uci show firewall 2>/dev/null | grep -cE '^firewall\\.@rule'; echo '## the LAST 4 @rule sections (mine should be the newest) ##'; uci show firewall 2>/dev/null | grep -E '^firewall\\.@rule\\[10[0-9]' ; echo '## any section mentioning my names / 0x302 / set_mark ##'; uci show firewall 2>/dev/null | grep -iE '0x302|set_mark|StarHub-box|P2P-src|gl_wired' ; echo '## full text of @rule[104] and [105] (if present) ##'; grep -A12 \"config rule\" /etc/config/firewall 2>/dev/null | grep -B1 -A12 -iE 'StarHub-box|P2P-src' | head -40", "firewall UCI state for my marks")

print("\n### 2) is the 0x302 mark actually live in nft/iptables right now? (the helper added it via iptables)")
q("echo '## iptables mangle PREROUTING 0x302 (helper's) count + sample ##'; iptables -t mangle -S PREROUTING 2>/dev/null | grep -c '0x302'; iptables -t mangle -S PREROUTING 2>/dev/null | grep '0x302' | head -3; echo '## nft any 0x302? ##'; nft list ruleset 2>/dev/null | grep -i '0x302' | head -3; echo '## confirm helper routing live ##'; ip rule show | grep -E '64000|0x302'; ip route show table 64000", "live 0x302 marks + routing")

print("\n### 3) which AdGuard client IP does the box use? (query-log: does .221 OR .195 appear as the StarHub-domain client?)")
q("echo '## AGH data: grep stats.db + any querylog for .221 vs .195 (recent) ##'; strings /etc/AdGuardHome/data/stats.db 2>/dev/null | grep -oE '192\\.168\\.8\\.(221|195)' | sort | uniq -c; echo '## is AGH logging to a file? (log.file was empty) ##'; grep -nE 'file:|enabled:' /etc/AdGuardHome/config.yaml | head; echo '## AGH auto-learned clients (persistent + runtime) - names/IPs ##'; grep -nA2 'persistent' /etc/AdGuardHome/config.yaml | head; echo '## conntrack: is .221 or .195 the one hitting AdGuard :3053 right now? ##'; timeout 6 conntrack -L 2>/dev/null | grep -E 'dst 192.168.8.1 dport 3053|dport 53' | grep -E 'src 192.168.8.221|src 192.168.8.195' | head", "which AdGuard client IP is the box")

b.close()
print("\nDONE (read-only cleanup+adguard recon)")
