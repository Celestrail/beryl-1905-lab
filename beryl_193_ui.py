"""Reach 193 at 192.168.18.1 via PC's static Ethernet 4. Log in, read state."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.18.1", "admin", PASS)
print("login sid:", "OK" if n.login() else "FAIL")
if not n.sid:
    print("No session — trying http instead of https")
    import requests
    r = requests.get("http://192.168.18.1/", timeout=10, verify=False, allow_redirects=True)
    print("HTTP:", r.status_code, r.url, r.text[:300])
    sys.exit(0)

# Basic state
for ep in [
    "whw_beacon_mode_app_status_web_app.cgi?getWorkMode",
    "whw_beacon_mode_app_status_web_app.cgi?getHostName",
    "whw_beacon_mode_app_status_web_app.cgi?getOnboardStatus",
    "whw_beacon_mode_app_status_web_app.cgi?getMgmtIP",
    "whw_beacon_mode_app_status_web_app.cgi?getMgmtIP",
    "whw_beacon_mode_app_status_web_app.cgi?getIP",
    "whw_beacon_mode_app_status_web_app.cgi?getBackhaulMode",
]:
    try:
        data = n.get(ep)
        print("%s -> %s" % (ep.split("?")[1], data))
    except Exception as ex:
        print("%s -> ERR %s" % (ep, str(ex)[:80]))

