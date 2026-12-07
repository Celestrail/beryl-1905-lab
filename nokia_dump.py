"""Login to Beacon 2 (193) and dump all read-only status endpoints."""
import os, sys, json
sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2, ENDPOINTS

b = Beacon2("192.168.8.193", "admin", os.environ["NOKIA_PASS"])
d = b.login()
print("=== login ===", json.dumps(d)[:300])
if not b.sid:
    sys.exit(1)

for name in ["routerinfo", "device_info", "status", "devices", "capabilities",
             "mesh", "beacon_mode", "wlan_config", "tr69", "tr369",
             "wan_internet", "lan_ipv4", "firewall", "upnp", "ddns",
             "clients", "diag", "log"]:
    ep = ENDPOINTS.get(name, name)
    try:
        r = b.get(ep)
    except Exception as e:
        print("\n##### %s : ERR %s" % (name, e)); continue
    txt = json.dumps(r, indent=1) if isinstance(r, (dict, list)) else str(r)
    print("\n##### %s (%s) : %d chars" % (name, ep, len(txt)))
    print(txt[:2500])
