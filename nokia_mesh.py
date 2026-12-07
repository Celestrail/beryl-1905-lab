"""Beacon 2 (193): mesh status, WAN/internet config, lan config - why TR-069 binds 192.168.8.197."""
import os, sys, json
sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2

b = Beacon2("192.168.8.193", "admin", os.environ["NOKIA_PASS"])
b.login()

for name, ep in [
    ("MESH", "mesh_status_web_app.cgi"),
    ("WAN_INTERNET", "wan_internet_status_web_app.cgi"),
    ("WAN_CONFIG_GLB", "wan_config_glb_status_web_app.cgi"),
    ("LAN_IPV4", "lan_ipv4_status_web_app.cgi"),
    ("LAN_IPV6", "lan_ipv6_status_web_app.cgi"),
    ("SNTP", "sntp_status_web_app.cgi"),
    ("UPNP", "upnp_status_web_app.cgi"),
    ("DEVICE_NAME", "device_name_status_web_app.cgi"),
]:
    try:
        r = b.get(ep)
        print("\n##### %s (%s) #####" % (name, ep))
        print(json.dumps(r, indent=1)[:2600])
    except Exception as e:
        print("\n##### %s ERR %s" % (name, str(e)[:100]))
