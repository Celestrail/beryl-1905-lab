"""READ-ONLY batch 6: separate 'ISP blocks p2p/icmp on mobile' from 'mobile leg dead'.
No writes. The user says mobile is ON; seeding (torrent) fails -> carrier-level
block. Confirm what sta1 CAN reach vs CANNOT."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=45)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:95]))
    print(out if out.strip() else "(empty)")

print("### 1) is sta1 UP at L2/L3 right now? (carrier vs config question)")
q("echo 'sta1 operstate:'; cat /sys/class/net/sta1/operstate 2>/dev/null; echo 'sta1 ip:'; ip -4 -o addr show dev sta1 2>/dev/null; echo 'sta1 assoc (iw):'; iw dev 2>/dev/null | grep -A3 sta1 | grep -iE 'SSID|managed'; echo 'sta1 gateway reachable (ARP):'; ip neigh show 10.239.12.58 2>/dev/null")

print("\n### 2) what CAN sta1 reach? (broad: http/443 to common endpoints, 3s each, TCP not ICMP)")
q("for h in 1.1.1.1 8.8.8.8 google.com cloudflare.com github.com; do echo -n \"$h via sta1: \"; timeout 3 ip -4 route get $h 2>/dev/null >/dev/null && ping -I sta1 -c1 -W2 $h >/dev/null 2>&1 && echo 'PING-ok' || (timeout 4 sh -c 'exec 3<>/dev/tcp/1.1.1.1/443' 2>/dev/null && echo 'TCP-443-open' || echo 'icmp/tcp-blocked-or-down'); done")

print("\n### 3) TCP-CONNECT to internet per leg (the real test - ping may be ICMP-blocked)")
q("echo '== eth0 -> 443 (1.1.1.1) =='; timeout 5 sh -c 'exec 3<>/dev/tcp/1.1.1.1/443' 2>/dev/null && echo 'eth0 TCP-443 OK' || echo 'eth0 TCP-443 FAIL'")
q("echo '== sta1 direct TCP egress via curl --interface (no route mutation) =='; which curl >/dev/null 2>&1 || echo '(no curl on box)'; timeout 8 curl -s -o /dev/null -w 'sta1 http:%{http_code} remote:%{remote_ip}\\n' --interface sta1 --connect-timeout 6 https://1.1.1.1/ 2>&1 | head -3 || echo 'sta1 curl egress failed (no egress, no curl, or blocked)'")

print("\n### 4) the p2p block hypothesis: can sta1 reach high-port / non-443 (seed ports)?")
q("echo '== sta1 -> 6881/8080/80 (torrent/p2p-ish ports), 3s each =='; for p in 80 6881 8080 443; do echo -n \"port $p via sta1: \"; timeout 4 sh -c \"exec 3<>/dev/tcp/1.1.1.1/$p\" 2>/dev/null && echo OPEN || echo 'closed/filtered'; done; echo '(note: 1.1.1.1 is not a torrent peer - this tests generic per-port carrier filtering on the mobile path)')")

b.close()
print("\nDONE (read-only)")
