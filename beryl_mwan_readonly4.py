"""READ-ONLY batch 4 (decisive): PROVE the spread + is the 2nd leg managed?
No writes. This is the last probe batch; then verdict."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=45)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:95]))
    print(out if out.strip() else "(empty)")

print("### 1) BOTH uplinks independently reach the internet? (per-iface ping, 1 pkt each)")
q("echo 'eth0(116.87.x wired ISP):'; ping -I eth0 -c1 -W1 1.1.1.1 2>&1 | grep -E 'bytes|unreachable|no route' ; echo 'sta1(10.239.12.x Redmi mobile):'; ping -I sta1 -c1 -W1 1.1.1.1 2>&1 | grep -E 'bytes|unreachable|no route'")

print("\n### 2) source-IP pinning: does forcing source on each leg route via that leg?")
q("echo -n 'from eth0 src: '; ip route get 1.1.1.1 from 116.87.201.156 2>/dev/null | sed -n 's/.*dev \\([a-z0-9]*\\).*/\\1/p'; echo -n 'from sta1 src: '; ip route get 1.1.1.1 from 10.239.12.43 2>/dev/null | sed -n 's/.*dev \\([a-z0-9]*\\).*/\\1/p'")

print("\n### 3) is sta1 (Redmi mobile leg) a tracked kmwan/netifyd member, or raw ECMP?")
q("grep -rE 'sta1|10.239.12' /etc/config/kmwan /etc/config/netifyd* /etc/config/firewall* 2>/dev/null | head; echo '--- kmwan member iface names ---'; for m in wan wwan tethering; do printf '%s -> ' \"$m\"; uci -q get kmwan.$m.interface; done; echo '--- is sta1 the kmwan wwan or a separate autoconfig iface? ---'; ubus call gl-network status 2>/dev/null | grep -iE 'sta1|wwan|tethering|wan|interface' | head -20")

print("\n### 4) netifyd mode -R : what is it actually doing?")
q("cat /etc/init.d/netifyd 2>/dev/null | grep -iE 'balance|mode|redund|weight|start_stop' | head; echo '--- netifyd autoconfig state ---'; uci get netifyd-opkg.@netifyd[0].autoconfig 2>/dev/null; echo '--- kmwan global mode ---'; uci get kmwan.global.mode; uci get kmwan.global.level")

print("\n### 5) does measured-speed weighting already exist? (network-quality feeding kmwan/netifyd?)")
q("logread -e 600 2>/dev/null | grep -iE 'kmwan|netify|balance|nexthop|weight' | tail -15; echo '--- gl-dpi qos active? ---'; uci get gl_dpi_qos.@qos[0].active_mode 2>/dev/null")

b.close()
print("\nDONE (read-only, final)")
