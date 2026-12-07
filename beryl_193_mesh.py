"""Read 193's mesh view, then fire the join trigger (mesh_web_app.cgi?add)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.18.1", "admin", PASS)
print("login:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)

# 1) current mesh view
try:
    st = n.get("mesh_status_web_app.cgi")
    print("=== mesh_status_web_app.cgi ===")
    print(json.dumps(st, indent=1)[:1200])
except Exception as ex:
    print("mesh_status ERR:", str(ex)[:120])

