"""READ-ONLY recon 2 (tight timeouts): source of the metric-1/2 static defaults,
kmwan track capability, route_policy/gl_dpi_qos for C."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=40):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("uci show network.wan 2>/dev/null; echo '----'; uci show network.wwan 2>/dev/null", "full wan + wwan interface UCI (find metric source)")
q("ls /tmp/.kmwan* /var/lib/kmwan 2>/dev/null; echo '---'; cat /tmp/kmwan.status 2>/dev/null; echo '--- kmwan log ---'; logread -e 800 2>/dev/null | grep -iE 'kmwan' | tail -20", "kmwan state files + log")
q("timeout 8 strings /usr/sbin/kmwan 2>/dev/null | grep -iE 'tcp|udp|ping|track' | sort -u | head -20; echo 'exit ok'", "kmwan binary: does it support non-ping tracks?", 60)
q("uci show route_policy 2>/dev/null | head -40", "route_policy UCI (policy routing options)")
q("uci show gl_dpi_qos 2>/dev/null | head -30; echo '---'; uci show gl_dpi 2>/dev/null | grep -iE 'category|p2p|bit' | head -20", "gl_dpi_qos + gl_dpi (P2P steering options)")
q("cat /tmp/dhcp.leases 2>/dev/null; echo '---'; ip -4 -o addr show | grep -vE 'lo|br-lan'", "DHCP leases + all global IPs (identify P2P client)")

b.close()
print("\nDONE (read-only recon 2)")
