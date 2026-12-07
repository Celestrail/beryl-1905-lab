"""READ-ONLY: confirm persisted UCI marks, live 0x302 chain, and routing proofs."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=45):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:200])

q("echo 'total @rule sections: '; uci show firewall | grep -cE '^firewall\\.@rule'; echo '--- sections 103-105 (the ones I added) ---'; for i in 103 104 105; do echo \"## @rule[$i] ##\"; uci -q get \"firewall.@rule[$i].name\" 2>/dev/null; uci -q get \"firewall.@rule[$i].src_ip\" 2>/dev/null; uci -q get \"firewall.@rule[$i].target\" 2>/dev/null; uci -q get \"firewall.@rule[$i].set_mark\" 2>/dev/null; done", "persisted @rule marks")

q("echo '== mangle PREROUTING 0x302 count =='; iptables -t mangle -S PREROUTING 2>/dev/null | grep -c '0x302'; echo '== nft 0x302 anywhere =='; nft list ruleset 2>/dev/null | grep '0x302' | head -3; echo '== UCI set_mark in firewall config =='; grep -cE 'set_mark|0x302' /etc/config/firewall 2>/dev/null || echo 0", "0x302 live check")

q("echo '== P2P marked (fwmark 0x302) -> ? =='; ip route get 1.1.1.1 fwmark 0x302 2>/dev/null | head -3; echo '== box .221 by source -> ? =='; ip route get 1.1.1.1 from 192.168.8.221 2>/dev/null | head -3; echo '== box .221 -> .1 (MUST stay br-lan) =='; ip route get 192.168.8.1 from 192.168.8.221 2>/dev/null | head -2; echo '== UNMARKED 8.8.8.8 (netifyd ECMP) =='; ip route get 8.8.8.8 2>/dev/null | head -5", "routing proofs")

b.close()
print("\nDONE")
