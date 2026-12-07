"""Full authorizedcgi list from 193's capabilities - hunt the router->agent/mesh-mode writer."""
import os, sys, json, re, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

n = Beacon2(host, user, pw)
if not n.login():
    print("login FAILED"); sys.exit(1)

cap = None
for attempt in range(4):
    try:
        cap = n.get("capabilities_status_web_app.cgi")
        if cap and "authorizedcgi" in json.dumps(cap):
            break
    except Exception as ex:
        print("attempt %d ERR %s" % (attempt+1, str(ex)[:60]))
        time.sleep(3)
        n = Beacon2(host, user, pw)
        if not n.login():
            time.sleep(3)
if not cap:
    print("capabilities unreachable"); sys.exit(1)

full = json.dumps(cap, default=str)
cgs = sorted(set(re.findall(r'"([a-zA-Z_0-9?&=.-]*web_app\.cgi[^"]*)"', full)))
print("TOTAL authorized/CGI refs:", len(cgs))
print("\n==== ALL cgi refs ====")
for c in cgs:
    print("  ", c)
print("\n==== FILTER: mode/beacon/mesh/root/rgw/serial/onboard/reset/factory/ap_mode ====")
for c in cgs:
    if re.search(r"beacon|mesh|mode|root|rgw|serial|onboard|reset|factory|bsgs|xlink", c, re.I):
        print("  **", c)
print("DONE")

