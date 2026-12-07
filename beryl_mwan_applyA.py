"""APPLY A: make the netifyd/balancer ECMP multipath the SOLE default-route owner.
Steps: snapshot -> set wan/wwan defaultroute=0 -> commit -> verify -> distribution
re-test -> rollback if broken. Busybox-ash safe. Prints everything."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## PRE-SNAPSHOT (for rollback)")
q("uci show network.wan.defaultroute 2>&1; uci show network.wwan.defaultroute 2>&1; echo '--- defaults now ---'; ip route show default; echo '--- egress sanity (curl google 204, 8s) ---'; timeout 8 curl -s -o /dev/null -w 'google204=%{http_code} ' http://www.google.com/generate_204; echo ok", "pre-snapshot")

print("\n## A1: disable per-interface default routes (wan + wwan); commit (ucitrack auto-reloads)")
q("uci set network.wan.defaultroute='0' && uci set network.wwan.defaultroute='0' && uci commit network && echo 'committed'", "uci commit A")
time.sleep(10)

print("\n## A2: verify default-route ownership + egress still alive")
q("ip route show default; echo '---'; ip route get 8.8.8.8 2>/dev/null | head -4; echo '--- egress: google 204 ---'; timeout 8 curl -s -o /dev/null -w 'google204=%{http_code} ' http://www.google.com/generate_204; echo ok; echo '--- LAN still up ---'; ip -4 -o addr show br-lan 2>/dev/null", "post-A verification")

print("\n## A3: distribution re-test (4 parallel downloads, 20s, rx deltas)")
q("( for i in 1 2 3 4 5 6; do printf 't%s e_rx=%s s_rx=%s\\n' $i $(cat /sys/class/net/eth0/statistics/rx_bytes) $(cat /sys/class/net/sta1/statistics/rx_bytes); sleep 4; done ) > /tmp/rxlog2 & curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso >/dev/null 2>&1 & curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso >/dev/null 2>&1 & curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso >/dev/null 2>&1 & curl -s -o /dev/null --max-time 18 http://mirrors.aliyun.com/ubuntu-releases/24.04/ubuntu-24.04.3-live-server-amd64.iso >/dev/null 2>&1 & wait; sleep 1; cat /tmp/rxlog2; awk -F'[= ]' '{e[NR]=$3; s[NR]=$5} END{print \"eth0 rx delta:\", e[NR]-e[1]; print \"sta1 rx delta:\", s[NR]-s[1]}' /tmp/rxlog2", "post-A distribution test", timeout=120)

b.close()
print("\nDONE A. Rollback if broken: uci set network.wan.defaultroute='1'; uci set network.wwan.defaultroute='1'; uci commit network")
