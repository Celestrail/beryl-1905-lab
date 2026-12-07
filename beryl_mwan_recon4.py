"""READ-ONLY recon 4: real download distribution (rx), curl-based TCP track matrix,
netifyd track capabilities, health-state access."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=90):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("### 1) real download distribution: rx_bytes deltas during 4 parallel streams (20s)")
q("( for i in 1 2 3 4 5 6; do printf 't%s e_rx=%s s_rx=%s\\n' $i $(cat /sys/class/net/eth0/statistics/rx_bytes) $(cat /sys/class/net/sta1/statistics/rx_bytes); sleep 4; done ) > /tmp/rxlog & ( curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso; echo \"d1: $?\"; ) > /tmp/d1 & ( curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso; echo \"d2: $?\"; ) > /tmp/d2 & ( curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso; echo \"d3: $?\"; ) > /tmp/d3 & ( curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso; echo \"d4: $?\"; ) > /tmp/d4 & wait; cat /tmp/d1 /tmp/d2 /tmp/d3 /tmp/d4; cat /tmp/rxlog; echo '--- rx deltas (e_rx col3, s_rx col5 with FS [= ]) ---'; awk -F'[= ]' '{e[NR]=$3; s[NR]=$5} END{print \"eth0 rx delta:\", e[NR]-e[1]; print \"sta1 rx delta:\", s[NR]-s[1]}' /tmp/rxlog", "download rx distribution", timeout=120)

print("\n### 2) ECMP hash check: 30 varied source IPs -> which dev?")
q("for i in $(seq 1 30); do ip route get 114.114.114.114 from 10.9.$((i%8)).$((i%5+1)) 2>/dev/null | grep -oE 'dev [a-z0-9]+' | head -1; done | sort | uniq -c; echo '--- plain repeated (same flow):'; for i in 1 2 3; do ip route get 114.114.114.114 2>/dev/null | grep -oE 'dev [a-z0-9]+' | head -1; done", "ECMP nexthop selection by flow hash")

print("\n### 3) curl TCP matrix for track-target candidates (4s each)")
q("for h in 1.1.1.1 8.8.8.8 114.114.114.114 223.5.5.5 baidu.com cloudflare.com; do printf '%s:443 ' $h; timeout 6 curl -s -o /dev/null --connect-timeout 4 -w '%{http_code} ' https://$h/ 2>/dev/null; echo \"(000=conn-fail)\"; done", "curl 443 matrix (default routing)", timeout=90)
q("echo '== same via mobile leg (bind 10.239.12.43) =='; for h in 114.114.114.114 223.5.5.5 baidu.com; do printf '%s:443 ' $h; timeout 8 curl -s -o /dev/null --interface sta1 --connect-timeout 5 -w '%{http_code} ' https://$h/ 2>/dev/null; echo \"(000=conn-fail)\"; done", "curl 443 matrix via sta1", timeout=90)

print("\n### 4) netifyd track types + health state access")
q("strings /usr/sbin/netifyd 2>/dev/null | grep -iE '^(tcp|udp|icmp|ping|track)' | sort -u | head -20; echo '---'; strings /usr/sbin/netifyd 2>/dev/null | grep -iE 'track.*proto|proto.*track|tracktype' | head -10", "netifyd strings: supported track types", timeout=60)
q("ubus call hotplug.kmwan get 2>&1 | head -10; ubus call hotplug.net status 2>&1 | head -20; ubus list | grep -iE 'hotplug|netif' ; echo '---'; ls /tmp/.netify* /var/lib/netify* 2>/dev/null; logread -e 50 2>/dev/null | tail -8", "health state access + logs")

b.close()
print("\nDONE (read-only recon 4)")
