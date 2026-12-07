"""READ-ONLY: dump the balancer UCI layer so we know exactly which route sections
to remove and how the UI (Beryl Control > Internet Balancer) maps onto them."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label=None, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label or cmd[:80]))
    print(out if out.strip() else "(empty)")

q("echo '### 1) all network route sections (the ones that produce default records)'; uci show network 2>/dev/null | grep -iE 'route|default'", "network route sections")
q("echo '### 2) full kmwan config (members, mode, health checks)'; uci show kmwan 2>/dev/null", "kmwan full config")
q("echo '### 3) netifyd / balancer-related config files on disk'; ls /etc/config/; echo '---'; for f in /etc/config/netifyd /etc/config/gl-balance /etc/config/gl-network; do echo \"== $f ==\"; cat $f 2>/dev/null || echo '(absent)'; done", "balancer config files")
q("echo '### 4) who installed the multipath default? (kmwan/netifyd log tail)'; logread -e 400 2>/dev/null | grep -iE 'kmwan|netifyd|balance|default|nexthop' | tail -25", "balancer log tail")
q("echo '### 5) how the UI (ubus gl-network) names the uplinks'; ubus call gl-network status 2>&1 | head -40; echo '--- gl-balancer? ---'; ubus list 2>/dev/null | grep -iE 'balance|wan|net|kmwan'", "ubus balancer objects")
q("echo '### 6) current exact default route records (post-diagnosis baseline)'; ip route show default; echo '---'; ip route get 8.8.8.8", "baseline routes")
b.close()
print("\nDONE (read-only)")
