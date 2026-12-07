"""Repoint 193's is_rgwSerialNo off its own serial (ALCLB2B28282) -> the adopting gateway.
Reach 193 via 18.1 (PC cable) / 8.193. Read the exact field, find the setter CGI, apply.
Bounded: read first, set only if a real setter exists.
"""
import os, sys, json, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
n = None; host=None
for h in ["192.168.18.1","192.168.8.193"]:
    try:
        c = Beacon2(h,"admin",PASS)
        if c.login():
            n=c; host=h; break
    except Exception:
        pass
if not n:
    print("193 UI DOWN on .18.1/.8.193 -> needs a physical reset to yellow first, then run this.")
    sys.exit(0)
print("reached 193 at", host)

# read current is_rgwSerialNo + BSGS/operator fields
st = n.get("device_status_web_app.cgi?getroot")
s = json.dumps(st)
m = re.search(r'ALCL[0-9A-Z]{8}', s)
print("is_rgwSerialNo now:", m.group(0) if m else "(none in getroot)")
print("getroot:", s[:500])

# try the mode-app status endpoints that carry rgw/onboard state
for ep in ["whw_beacon_mode_app_status_web_app.cgi?getOnboardStatus",
           "whw_beacon_mode_app_status_web_app.cgi?getWorkMode",
           "whw_beacon_mode_app_status_web_app.cgi?rgwSerialNo",
           "whw_beacon_mode_app_status_web_app.cgi?getRgwSerialNo",
           "whw_beacon_mode_app_status_web_app.cgi"]:
    try:
        r = n.get(ep); print("\n%s ->" % ep.split("?")[-1], json.dumps(r)[:300])
    except Exception as ex:
        print("\n%s -> ERR %s" % (ep.split("?")[-1], str(ex)[:60]))
print("DONE-READ")

