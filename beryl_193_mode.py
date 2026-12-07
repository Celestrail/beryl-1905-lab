"""Probe 193's mode-setter + root status to pick between mode-flip and deep factory."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.18.1", "admin", PASS)
print("login:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)

for ep in [
    "whw_beacon_mode_app_web_app.cgi",
    "device_status_web_app.cgi?getroot",
    "device_status_web_app.cgi?rootalias",
]:
    try:
        r = n.get(ep)
        print("\n=== %s ===" % ep)
        print(json.dumps(r, indent=1)[:700])
    except Exception as ex:
        print("\n=== %s === ERR %s" % (ep, str(ex)[:100]))

