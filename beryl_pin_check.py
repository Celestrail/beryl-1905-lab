"""READ-ONLY: verify 192.168.8.221 (the StarHub box) live lease + MAC, and whether
a DHCP pin (host reservation) for that MAC already exists on Beryl."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=40):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("echo '## current lease for .221 (MAC + expiry + hostname) ##'; grep ' 192.168.8.221 ' /tmp/dhcp.leases 2>/dev/null || echo '.221 NOT currently leased'; echo '## ARP state for .221 ##'; ip -4 neigh show 192.168.8.221 2>/dev/null; echo '## all leases sorted by expiry (which are live now?) ##'; cat /tmp/dhcp.leases 2>/dev/null | sort -rn | head -8; date +%s", "live .221 lease + ARP")

q("echo '## EXISTING dhcp host pins (reservations) ##'; uci show dhcp | grep -E 'config host' -A6 | head -60; echo '## grep known candidate MACs in dhcp config ##'; grep -iE '44:05:3f|host' /etc/config/dhcp 2>/dev/null | head; echo '## is the MAC MAC_07 (old .221 lease) present anywhere (ARP/leases/history)? ##'; grep -ril '44:05:3f' /tmp/dhcp.leases 2>/dev/null && grep -i '44:05:3f' /tmp/dhcp.leases || echo 'not in current leases'", "existing DHCP reservations")

b.close()
print("\nDONE (read-only .221 pin check)")

