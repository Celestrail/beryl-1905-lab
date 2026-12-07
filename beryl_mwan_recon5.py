"""READ-ONLY recon 5: discover the route_policy daemon's native rule schema (via
enum, from-type options, port options) so C uses the UI-visible mechanism."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("ls /usr/bin/gl-* /usr/sbin/gl-* 2>/dev/null | head -40; echo '--- daemons: ---'; ps w 2>/dev/null | grep -iE 'route|policy|netify|kmwan' | grep -v grep", "find route_policy daemon")
q("B=$(ls /usr/bin/gl-route* /usr/sbin/gl-route* 2>/dev/null | head -1); echo \"binary: $B\"; timeout 8 strings $B 2>/dev/null | grep -iE '^(via|wan|wwan|novpn|tunnel|mark|from_|dst_|src_|port|rule|process|device)' | sort -u | head -40", "route_policy binary: option vocabulary", 60)
q("echo '## ubus objects for route policy'; ubus list 2>/dev/null | grep -iE 'route|policy|rrdns'; echo '## try methods'; for o in network.rrdns; do for m in list get config rules; do echo \"-- $o.$m\"; timeout 5 ubus call $o $m 2>&1 | head -8; done; done", "ubus route_policy method discovery", 60)
q("echo '## firewall fw version (fw4? iptables?)'; firewall4 info 2>/dev/null | head -5 || firewall info 2>/dev/null | head -5; iptables -t mangle -L 2>/dev/null | head -5; nft list tables 2>/dev/null | head -10", "firewall stack")

b.close()
print("\nDONE (read-only recon 5)")
