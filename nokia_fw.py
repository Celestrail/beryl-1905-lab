"""Beacon 2: full authorizedcgi list + TR-069 / firmware update path (read-only)."""
import os, sys, json, re
sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2

b = Beacon2("192.168.8.193", "admin", os.environ["NOKIA_PASS"])
b.login()

cap = b.get("capabilities_status_web_app.cgi")
auth = cap.get("authorizedcgi", [])
print("=== FULL authorizedcgi (%d) ===" % len(auth))
for a in auth:
    print("  ", a)

print("\n=== any firmware/upgrade CGI anywhere? ===")
hits = [a for a in auth if re.search(r"upgrad|firm|image|flash|ota|bbdr", a, re.I)]
print(hits or "NONE -> no user-initiated firmware update in this WebUI")

# TR-069 status: try query variants
for q in ["", "?v=tr69", "?getroot", "?glb"]:
    try:
        r = b.get("tr69_status_web_app.cgi" + q)
        print("\ntr69%s ->" % q, json.dumps(r)[:1200])
        break
    except Exception as e:
        print("\ntr69%s ERR %s" % (q, str(e)[:80]))

# tr369 variants
for q in ["", "?v=usp", "?glb"]:
    try:
        r = b.get("tr369_status_web_app.cgi" + q)
        print("\ntr369%s ->" % q, json.dumps(r)[:1200])
        break
    except Exception as e:
        print("\ntr369%s ERR %s" % (q, str(e)[:80]))

# log variants (last resort for update history)
for q in ["?vlog_glb", "?info"]:
    try:
        r = b.get("log_status_web_app.cgi" + q)
        print("\nlog%s ->" % q, json.dumps(r)[:800])
    except Exception as e:
        print("\nlog%s ERR %s" % (q, str(e)[:80]))
