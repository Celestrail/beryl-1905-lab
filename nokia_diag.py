"""Beacon 2 (193): read live diagnostics status to learn the ping parameter names."""
import os, sys, json
sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2

b = Beacon2("192.168.8.193", "admin", os.environ["NOKIA_PASS"])
print("login:", json.dumps(b.login())[:200])

for ep in ["diag_status_web_app.cgi", "troubleshooting_status_web_app.cgi"]:
    print("\n##### %s #####" % ep)
    try:
        print(json.dumps(b.get(ep), indent=1)[:3000])
    except Exception as e:
        print("ERR", str(e)[:200])
