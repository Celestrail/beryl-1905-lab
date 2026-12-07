"""Firmware/upgrade surface of Beacon 2 root (193). Read-only only."""
import os, sys, json, re
sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2

b = Beacon2("192.168.8.193", "admin", os.environ["NOKIA_PASS"])
print("login:", json.dumps(b.login())[:200])

# full authorizedcgi -> look for firmware/upgrade/tr069/restore/reboot entries
cap = b.get("capabilities_status_web_app.cgi")
auth = cap.get("authorizedcgi", []) if isinstance(cap, dict) else []
print("\n=== authorizedcgi total: %d ===" % len(auth))
upg = [a for a in auth if re.search(r"upgrad|firmware|reboot|restore|tr069|tr369|expire|version|image|flash|whw_beacon|firewall|log_", a, re.I)]
print("fw/upgrade/admin related:")
for a in upg:
    print("  ", a)

# other keys of capabilities
print("\n=== capabilities other keys ===")
for k, v in cap.items():
    if k != "authorizedcgi":
        print(k, "=", json.dumps(v)[:200])

# retry endpoints that dropped, with proper query strings
tries = [
    ("beacon_mode", "whw_beacon_mode_app_status_web_app.cgi?getWorkMode"),
    ("firewall", "firewall_status_web_app.cgi?fire"),
    ("tr69", "tr69_status_web_app.cgi"),
    ("tr369", "tr369_status_web_app.cgi"),
    ("check_expire", "check_expire_web_app.cgi"),
    ("log", "log_status_web_app.cgi"),
    ("log_info", "log_status_web_app.cgi?info"),
    ("rootalias", "device_status_web_app.cgi?rootalias"),
    ("statistics", "statistics_status_web_app.cgi"),
    ("wlan_5g", "wlan_config_status_web_app.cgi?v=11ac"),
]
print("\n=== endpoint retries ===")
for name, ep in tries:
    try:
        r = b.get(ep)
        txt = json.dumps(r, indent=1) if isinstance(r, (dict, list)) else str(r)
        print("\n##### %s (%s) : %d chars" % (name, ep, len(txt)))
        print(txt[:1600])
    except Exception as e:
        print("\n##### %s ERR %s" % (name, str(e)[:120]))
