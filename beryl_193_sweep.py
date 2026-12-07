"""Broad, fast sweep of 193's mode writer in ONE session (re-login only on drop):
 - probe ?getWorkMode on the WRITER cgi (does it speak the status verb?)
 - sweep param x value combos; any result:0 wins, re-check workMode after each hit.
If all return reason 6, conclude operator-locked (no user-side writer) and stop."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    for _ in range(3):
        n = Beacon2(host, user, pw)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

n = fresh()
if not n:
    print("no session"); sys.exit(1)

def post(url, data=""):
    global n
    for _ in range(4):
        try:
            r = n.s.post(n.base + url, data=data or ("csrf_token=%s" % n.token), timeout=15)
            return r.status_code, r.text.strip()[:220]
        except Exception as ex:
            print("   (conn drop, re-login)", str(ex)[:50])
            time.sleep(4)
            n = fresh()
            if not n:
                return -1, "no session"
    return -1, "gave up"

# A) status verb on the writer cgi?
c, b = post("/whw_beacon_mode_app_web_app.cgi?getWorkMode")
print("writer?getWorkMode ->", c, ":", b)

params = ["setWorkMode", "workMode", "beaconMode", "mode", "wmode"]
values = ["AP", "AGENT", "AP_AGENT", "agent", "BSS", "STA", "client", "0", "1", "2", "AP_MODE", "ap"]
for p in params:
    for v in values:
        c, b = post("/whw_beacon_mode_app_web_app.cgi?%s=%s" % (p, v))
        tag = ""
        if '"result":0' in b:
            tag = "  <<< RESULT 0"
        elif '"reason":6' not in b and '"reason": 6' not in b and c != -1:
            tag = "  <<< UNUSUAL: " + b[:120]
        print("%s=%-9s -> %s : %s%s" % (p, v, c, b[:110], tag))
        if '"result":0' in b:
            time.sleep(5)
            print("   workMode now:", post("/whw_beacon_mode_app_status_web_app.cgi?getWorkMode")[1])
            break
    else:
        continue
    break
print("DONE")

