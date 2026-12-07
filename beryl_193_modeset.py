"""Defensive probe of 193 for the router->agent mode writer (UI drops connections)."""
import os, sys, json, re, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    return Beacon2(host, user, pw)

n = fresh()
if not n.login():
    print("login FAILED"); sys.exit(1)
print("login OK, sid", n.sid[:12])

def safe_get(ep, extra="", label=""):
    for attempt in range(3):
        m = fresh()
        if not m.login():
            time.sleep(2); continue
        try:
            d = m.get(ep, extra)
            print("\n==== %s ====" % (label or ep))
            print(json.dumps(d, indent=1)[:1800])
            return d
        except Exception as ex:
            print("get %s attempt %d ERR: %s" % (label or ep, attempt+1, str(ex)[:80]))
            time.sleep(2)
    return None

wm = safe_get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode", "", "workMode")
if wm and "workMode" in json.dumps(wm):
    print("\n** 193 workMode =", wm.get("workMode"), "**")

bm = safe_get("whw_beacon_mode_app_status_web_app.cgi", "", "beacon_mode full")
cap = safe_get("capabilities_status_web_app.cgi", "", "capabilities")
if cap:
    caps_all = json.dumps(cap, default=str)
    hits = sorted(set(re.findall(r'"([a-zA-Z_0-9?&=.-]*web_app\.cgi[^"]*)"', caps_all)))
    print("\n==== candidate write CGI refs in capabilities ====")
    found = False
    for m in hits:
        if re.search(r"set|add|do_|restore|mode|root|rgw|bsgs|serial|onboard|join|client|bridge|update|apply|save", m, re.I):
            print("  ", m); found = True
    if not found: print("  (none matched)")
    print("total web_app refs:", len(hits))
print("DONE")

