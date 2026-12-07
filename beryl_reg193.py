"""Read what Beryl has registered for 193 and 195 (dhcp + gl-client)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, out, err = b.run("uci show dhcp | sed -n '170,210p'", timeout=15)
print("=== /etc/config/dhcp lines 170-210 (beacon entries) ===")
print(out)

rc, out, err = b.run("uci show gl-client | sed -n '60,95p'", timeout=15)
print("=== /etc/config/gl-client lines 60-95 ===")
print(out)

# Which interface is 193's host entry pinned to?
rc, out, err = b.run("for i in $(seq 0 40); do mac=$(uci -q get dhcp.@host[$i].mac 2>/dev/null); [ -n \"$mac\" ] && echo \"$i $mac iface=$(uci -q get dhcp.@host[$i].interface 2>/dev/null) ip=$(uci -q get dhcp.@host[$i].ip 2>/dev/null)\"; done", timeout=25)
print("=== all dhcp host entries ===")
print(out.strip() or "(none)")

b.close()
