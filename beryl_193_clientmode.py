"""Trigger 193 into client/bridge mode (the same state that made 195 adoptable).
UI-verified payload: POST whw_beacon_mode_app_web_app.cgi  csrf_token + act=setWorkMode&brEnable=1
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.18.1", "admin", PASS)
print("login:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)

try:
    print("workMode BEFORE:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as ex:
    print("workMode before ERR:", str(ex)[:80])

# Fire the client/bridge-mode trigger (UI's own payload)
body = "csrf_token=%s&act=setWorkMode&brEnable=1" % n.token
r = n.s.post("https://192.168.18.1/whw_beacon_mode_app_web_app.cgi", data=body, timeout=30)
print("setWorkMode resp:", r.status_code, r.text[:200])

time.sleep(20)

# Re-login (the box may have re-asserted its session); read back
try:
    n2 = Beacon2("192.168.18.1", "admin", PASS)
    if n2.login():
        print("workMode AFTER : ", n2.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        st = n2.get("mesh_status_web_app.cgi")
        print("root_info AFTER: ", st.get("root_info"))
        print("beacons AFTER  : ", st.get("beacon_detail") or st.get("beaconEntries"))
    else:
        print("re-login failed after trigger (may be rebooting into new mode)")
except Exception as ex:
    print("post-trigger ERR:", str(ex)[:100])
print("DONE")

