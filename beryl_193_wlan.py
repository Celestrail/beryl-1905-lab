"""Get 193's SSID + key via the app's own cgi (wlan_list_app.cgi / wlan_status_app.cgi)."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
print("login 28.1:", "OK" if n.login() else "FAIL")
if n.login():
    for c in ("wlan_list_app.cgi", "wlan_status_app.cgi", "wifi_ssid_status_app.cgi",
              "wlan_devices_status_app.cgi", "wlan_devices_app.cgi"):
        try:
            r = n.get(c)
            if isinstance(r, dict) and r and "404" not in json.dumps(r):
                print("\n-- %s ->\n%s" % (c, json.dumps(r)[:900]))
            else:
                print("-- %s: 404/none" % c)
        except Exception as e:
            print("-- %s ERR %s" % (c, str(e)[:50]))
    # also try the app's get_modules_status-ish broad one that lists SSIDs
    print("\nDONE")

