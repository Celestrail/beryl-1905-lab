"""Fire deep_factory with the EXACT UI payload: csrf_token + data= (empty)."""
import sys, os, urllib.parse, ssl, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.18.1", "admin", PASS)
print("login:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)

# pre-state
try:
    st = n.get("mesh_status_web_app.cgi")
    print("pre:", st.get("root_info"))
except Exception as ex:
    print("pre ERR:", str(ex)[:80])

# The UI posts: POST /restore_web_app.cgi?deep_factory  body: csrf_token=<token>&data=
r = n.s.post("https://192.168.18.1/restore_web_app.cgi?deep_factory",
             data="csrf_token=%s&data=" % n.token, timeout=30)
print("deep_factory(raw) status:", r.status_code, "body:", r.text[:300])

# also the plain factory default in the same exact shape, as a belt-and-braces
# (only if UI still reachable 15s later, i.e. deep reset did NOT start)
time.sleep(15)
try:
    n2 = Beacon2("192.168.18.1", "admin", PASS)
    up = n2.login()
    if up:
        print("193 UI STILL UP after 15s -> deep reset may not have started; firing factory_default too")
        r2 = n2.s.post("https://192.168.18.1/restore_web_app.cgi",
                       data="csrf_token=%s&data=" % n2.token, timeout=30)
        print("factory_default(raw) status:", r2.status_code, "body:", r2.text[:200])
    else:
        print("193 UI already down after 15s -> reset in progress")
except Exception:
    print("193 UI unreachable after 15s -> reset in progress")
print("DONE")

