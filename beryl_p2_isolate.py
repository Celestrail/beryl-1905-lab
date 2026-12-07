"""Read-only: confirm 195's backhaul is Beryl-direct (not via 193) before resetting 193."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
from nokia_beacon2 import Beacon2  # noqa

b = BerylSSH()
def brun(name, cmd, to=40):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== [beryl] %s (rc=%d) ====" % (name, rc))
    print(out[:1500] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:300])
    print()

# 1) Beryl ARP: physical path of 195
brun("arp", "ip neigh 2>/dev/null | grep -iE 'e0:1f:2b|ac:8f:a9'")
# 2) Which Beryl LAN port each beacon is on (the 195 backhaul must be Beryl's converted-WAN LAN port)
brun("brif", "ip link 2>/dev/null | grep -E 'br-lan|eth' | head; echo ---; brctl show br-lan 2>/dev/null")
# 3) Is there any L2/L3 dependency of 195 on 193? (route table on Beryl for 195)
brun("route", "ip route 2>/dev/null | grep -E '192.168.8|default'")

# 4) 195's own view: its WAN/lan config to see its uplink iface
n5 = Beacon2("192.168.8.195", "admin", os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__"))
# NOTE 195 only exposes UPnP (443 closed) -> cannot login. Rely on Beryl-side data instead.
# 5) Beryl DHCP lease table: confirm 195's lease is handed by Beryl's own DHCP (not 193)
brun("beryl_dhcp", "ubus call network.interface.lan status 2>/dev/null | head -40; echo ---; cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -iE 'e0:1f:2b|ac:8f:a9'")
brun("leases_all", "cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -iE '193|195' | head")

b.close()

