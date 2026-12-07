"""READ-ONLY recon 3: (1) load test - does ECMP/balancer actually distribute?
(2) TCP-connect matrix to pick a valid non-ICMP track target; (3) kmwan track
capability; (4) netifyd/kmwan logs."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("### 1) LOAD TEST: 4 parallel downloads, sample per-leg tx bytes every 4s")
q("rm -f /tmp/txlog; ( for i in 1 2 3 4 5 6 7 8; do printf 's%s eth0_tx=%s sta1_tx=%s\\n' $i $(cat /sys/class/net/eth0/statistics/tx_bytes) $(cat /sys/class/net/sta1/statistics/tx_bytes); sleep 4; done ) > /tmp/txlog & for i in 1 2 3 4; do curl -s -o /dev/null -L --max-time 25 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso & done; wait; sleep 1; cat /tmp/txlog; echo '--- per-leg tx deltas (bytes) across 32s window ---'; awk -F'[= ]' '{e[NR]=$4; s[NR]=$6} END{print \"eth0:\", e[NR]-e[1]; print \"sta1:\", s[NR]-s[1]}' /tmp/txlog", "parallel download tx distribution", timeout=90)

print("\n### 2) TCP-CONNECT matrix (nc -z, 3s) - which targets can each leg reach?")
q("for t in '1.1.1.1 443' '8.8.8.8 443' '114.114.114.114 80' '223.5.5.5 80' '114.114.114.114 443' 'baidu.com 443'; do set -- $t; ip=$1; p=$2; o=$(timeout 5 nc -z -w 3 $ip $p 2>/dev/null && echo ethOK || echo ethFAIL); m=$(timeout 5 nc -z -w 3 $ip $p 2>/dev/null && echo ? || echo ?); echo \"$ip:$p wired=$o\"; done", "TCP matrix via default routing (wired-preferred)", timeout=60)
q("echo '== via mobile leg (bind src 10.239.12.43) =='; for t in '1.1.1.1 443' '114.114.114.114 80' '223.5.5.5 80' 'baidu.com 443' '114.114.114.114 443'; do set -- $t; ip=$1; p=$2; o=$(timeout 6 nc -z -w 3 -s 10.239.12.43 $ip $p 2>/dev/null && echo OK || echo FAIL); echo \"$ip:$p via-sta1=$o\"; done", "TCP matrix via mobile leg (source bind)", timeout=90)

print("\n### 3) kmwan/netifyd track capabilities (binary inspection, bounded)")
q("ls -la /usr/sbin/kmwan /usr/sbin/netifyd /usr/bin/kmwan /usr/bin/netifyd 2>/dev/null; for B in /usr/sbin/kmwan /usr/bin/kmwan; do [ -x $B ] && { echo \"== strings $B (track/proto) ==\"; timeout 6 strings $B 2>/dev/null | grep -iE '^(tcp|udp|icmp|ping)' | sort -u | head -15; }; done", "find kmwan/netifyd binaries + track types", 60)

print("\n### 4) balancer logs (who decided what, member states)")
q("logread -e 1500 2>/dev/null | grep -iE 'netify|kmwan|balance' | tail -25", "netifyd/kmwan log tail")

b.close()
print("\nDONE (read-only recon 3)")
