"""READ-ONLY recon 7: who consumes route_policy, its rule option names, and whether
a device-based via-wan rule is valid on this build."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## who reads route_policy (init scripts / binaries / hotplug)")
q("grep -rls 'route_policy' /etc/init.d /etc/hotplug.d /lib 2>/dev/null | head; echo '--- edgerouter init (first 60 lines) ---'; head -60 /etc/init.d/edgerouter 2>/dev/null", "route_policy consumers")
print("\n## route_policy option vocabulary from consuming script")
q("grep -hoE \"route_policy\\.[a-zA-Z_]+[0-9]*\\.[a-z_]+\" /etc/init.d/edgerouter /lib/uci* 2>/dev/null | sort -u | head -40; echo '--- via options seen ---'; grep -hoE \"via[^;']{0,40}\" /etc/init.d/edgerouter 2>/dev/null | sort -u | head -20", "route_policy option names")
print("\n## is there a UI-facing ubus/uci method to add rules? (luci/rpcd)")
q("ubus call system 2>/dev/null | head -3; echo '---'; ls /usr/lib/lua/luci 2>/dev/null | head -5; echo '--- uci add_route example from help ---'; uci -h 2>/dev/null | head -5", "UI rule plumbing")
print("\n## confirm PC's LAN IP (the seeding source) + its current default selection")
q("grep 'MAC_06' /tmp/dhcp.leases 2>/dev/null; echo '---'; ip neigh show 192.168.8.227 2>/dev/null; echo '--- default for PC source (pre-C baseline):'; ip route get 8.8.8.8 from 192.168.8.227 2>/dev/null | head -3", "PC LAN IP + pre-C routing")

b.close()
print("\nDONE (read-only recon 7)")

