"""READ-ONLY batch 8 (final): available net tools + longer per-leg ICMP (rule out
transient vs carrier ICMP-block). No writes, no state mutation."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=60)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:90]))
    print(out if out.strip() else "(empty)")

print("### 0) what net tools actually exist (so future tests use the right one)")
q("for t in wget curl nc ncatal python3 perl busybox; do printf '%-10s ' $t; command -v $t 2>/dev/null || echo '(missing)'; done; echo 'busybox applets:'; busybox 2>/dev/null | tr ' ' '\\n' | grep -iE '^(wget|curl|nc|ping|tftp)$'")

print("\n### 1) longer per-leg ICMP, 6 packets, 3s (is sta1 100% a block or just transient?)")
q("echo '== eth0 =='; ping -I eth0 -c6 -W1 1.1.1.1 2>&1 | tail -2; echo '== sta1 =='; ping -I sta1 -c6 -W1 1.1.1.1 2>&1 | tail -2")

print("\n### 2) sta1 -> a mobile-friendlier target (does the carrier pass some but not ping?)")
q("echo 'sta1 ping google 223.5.5.5 (AliDNS, CN carrier - likely allowed):'; ping -I sta1 -c3 -W1 223.5.5.5 2>&1 | tail -2; echo 'sta1 ping 114.114.114.114:'; ping -I sta1 -c3 -W1 114.114.114.114 2>&1 | tail -2")

print("\n### 3) is sta1's uplink actually moving bytes? (check RX counter delta over 3s on the phone gw path)")
q("r1=$(cat /sys/class/net/sta1/statistics/rx_bytes 2>/dev/null); sleep 3; r2=$(cat /sys/class/net/sta1/statistics/rx_bytes 2>/dev/null); echo \"sta1 rx delta over 3s: $((r2-r1)) bytes (0 = no traffic flowing in)\"; t1=$(cat /sys/class/net/sta1/statistics/tx_bytes 2>/dev/null); sleep 2; t2=$(cat /sys/class/net/sta1/statistics/tx_bytes 2>/dev/null); echo \"sta1 tx delta over 2s: $((t2-t1)) bytes\"")

b.close()
print("\nDONE (read-only, final)")
