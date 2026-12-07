"""Get 193's wifi SSID+key from its CGI layer so the S9 can attach to 193's own network."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
print("login 28.1:", "OK" if n.login() else "FAIL")
if n.login():
    # try the standard Nokia/Bridge wireless status endpoints (web_app variants)
    for c in ("whw_wireless_app.cgi", "whw_wireless_status_web_app.cgi",
              "whw_wifi_app.cgi", "whw_wifi_status_web_app.cgi",
              "whw_get_wl_status_app.cgi", "wl_status_app.cgi",
              "whw_wireless_web_app.cgi", "get_wireless_status_app.cgi",
              "whw_wifi_status_app.cgi", "whw_wifi_app.cgi"):
        try:
            r = n.get(c)
            if isinstance(r, dict) and r and "404" not in json.dumps(r):
                print("\n-- %s OK:\n%s" % (c, json.dumps(r)[:700]))
            else:
                print("-- %s: 404/none" % c)
        except Exception as e:
            print("-- %s ERR %s" % (c, str(e)[:50]))
print("DONE")

