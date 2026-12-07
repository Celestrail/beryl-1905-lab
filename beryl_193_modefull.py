"""Discover the exact mode-switch write: 193's full beacon_mode status (retry-fresh) +
probe the writer whw_beacon_mode_app_web_app.cgi (GET no-params to learn param format)."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh_login():
    for _ in range(4):
        n = Beacon2(host, user, pw)
        if n.login():
            return n
        time.sleep(3)
    return None

n = fresh_login()
if not n:
    print("no session"); sys.exit(1)

# full beacon_mode status (the one that dropped before)
for attempt in range(4):
    m = fresh_login() or n
    try:
        d = m.get("whw_beacon_mode_app_status_web_app.cgi")
        print("==== beacon_mode_app_status (full) ====")
        print(json.dumps(d, indent=1)[:2500])
        break
    except Exception as ex:
        print("full-status attempt %d ERR: %s" % (attempt+1, str(ex)[:70]))
        time.sleep(3)

# probe the writer CGI with no params (safe: learn the form)
for attempt in range(4):
    m = fresh_login()
    if not m: break
    try:
        r = m.s.post(m.base + "/whw_beacon_mode_app_web_app.cgi",
                     data="csrf_token=%s" % m.token, timeout=15)
        print("\n==== writer probe whw_beacon_mode_app_web_app.cgi (no params) ====")
        print("HTTP", r.status_code)
        print(r.text[:1500])
        break
    except Exception as ex:
        print("writer probe attempt %d ERR: %s" % (attempt+1, str(ex)[:70]))
        time.sleep(3)
print("DONE")

