"""READ-ONLY snapshot (pre A/B/C): full route-layer + balancer state.
Busybox-ash safe, no writes. Identifies who owns each default record and
whether kmwan can do TCP tracks."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("uci show network 2>/dev/null | grep -iE 'repeater|sta1|route|default|interface'", "network UCI: repeater/sta1/route/default sections")
q("echo '## uci show repeater'; uci show repeater 2>/dev/null | head -40; echo '## cat /etc/config/repeater'; cat /etc/config/repeater 2>/dev/null | head -60", "repeater UCI + config file")
q("echo '## ip rule'; ip rule; echo '## all default routes now'; ip route show default", "ip rule + current defaults")
q("ps w | grep -E 'netifyd|kmwan' | grep -v grep", "balancer daemons running")
q("logread -e 500 2>/dev/null | grep -iE 'netifyd|kmwan|repeater|default route' | tail -30", "log tail: who touched the routes")
q("echo '## network-quality UCI'; uci show network-quality 2>/dev/null | head -30", "network-quality UCI")
q("echo '## ubus hotplug.kmwan status'; ubus call hotplug.kmwan status 2>&1 | head -40", "ubus kmwan status")
q("echo '## scripts that write repeater/sta1 routes'; grep -rls 'repeater' /etc/hotplug.d /lib/netifd 2>/dev/null | head -10; grep -rls 'repeater' /usr/bin /usr/sbin 2>/dev/null | head -10; echo '## kmwan binary track-type support'; K=$(which kmwan 2>/dev/null); echo \"kmwan at: $K\"; strings \"$K\" 2>/dev/null | grep -iE 'track|tcp|ping|connect' | sort -u | head -25", "route writers + kmwan track capabilities")
q("echo '## route_policy UCI'; uci show route_policy 2>/dev/null | head -30; echo '## gl_dpi_qos UCI'; uci show gl_dpi_qos 2>/dev/null | head -20; echo '## dhcp leases'; cat /tmp/dhcp.leases 2>/dev/null", "route_policy + qos + leases (for P2P source pinning)")

b.close()
print("\nDONE (read-only snapshot)")
