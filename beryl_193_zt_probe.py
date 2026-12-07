"""Read 193's zero-touch onboarding state (the app's real setup surface), both CGI
families, to confirm the writers exist + current Beaconlist before I replay AddBeacon."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
n = Beacon2("192.168.8.193","admin",P)
if not n.login():
    print("193 .193 login failed - trying .18.1"); n = Beacon2("192.168.18.1","admin",P)
    if not n.login():
        print("193 unreachable"); sys.exit(1)

def probe(ep, label):
    try:
        d = n.get(ep)
        s = json.dumps(d)
        print("==== %s [%s] ====" % (label, ep))
        print(s[:700])
        return d
    except Exception as ex:
        print("==== %s [%s] ERR: %s ====" % (label, ep, str(ex)[:70]))
        return None

# zero-touch status, both families
probe("whw_zerotouch_status_app.cgi?gmode=get", "zerotouch-status (app)")
probe("whw_zerotouch_status_app.cgi", "zerotouch-status (bare)")
# is the AddBeacon writer reachable? probe a no-op DelBeacon w/ empty (safe-ish) - actually just
# confirm the endpoint responds by POSTing the status act on the onb cgi
for ep in ["whw_zerotouchonb_app.cgi", "whw_zerotouchonb_app.cgi?gmode=get"]:
    try:
        r = n.s.post(n.base + "/" + ep.split("?")[0], data="csrf_token=%s&gmode=get" % n.token, timeout=15)
        print("PROBE %s -> HTTP %s : %s" % (ep, r.status_code, r.text.strip()[:200]))
    except Exception as ex:
        print("PROBE %s ERR %s" % (ep, str(ex)[:60]))
    time.sleep(2)
# app-style workmode reader
probe("whw_beacon_mode_app.cgi?getWorkMode", "workmode (app)")
# current root + beacon table (web family, ground truth)
probe("mesh_status_web_app.cgi", "mesh_status (root+beacons)")
# the authorizedcgi list - does it include zerotouch?
try:
    cap = n.get("capabilities_status_web_app.cgi")
    caps_all = json.dumps(cap, default=str)
    import re
    zg = sorted(set(re.findall(r'"([a-z_0-9]*zerotouch[^"]*)"', caps_all)))
    print("\nauthorized zerotouch CGIs:", zg or "(none - zero-touch not in web authorized list, but may be authorized for app/L1)")
except Exception as ex:
    print("cap ERR", str(ex)[:60])
print("DONE")

