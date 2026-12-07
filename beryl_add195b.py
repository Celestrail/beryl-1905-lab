"""Same as beryl_add195 but target 193 via 192.168.8.193 (its current mgmt IP through 195)."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
SERIAL195 = "ALCLB2A55934"
HOST = "192.168.8.193"

n = Beacon2(HOST, "admin", PASS)
print("login %s:" % HOST, "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)

try:
    print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as ex:
    print("workMode ERR:", str(ex)[:80])

try:
    nb = n.get("neighboring_AP_web_app.cgi")
    s = json.dumps(nb)
    print("neighboring_AP:", s[:500])
except Exception as ex:
    print("neighboring_AP ERR:", str(ex)[:100])

try:
    r = n.s.post("https://%s/mesh_web_app.cgi?add" % HOST,
                 data="csrf_token=%s&SerialNumber=%s" % (n.token, SERIAL195), timeout=45)
    print("mesh add resp:", r.status_code, r.text[:200])
except Exception as ex:
    print("mesh add err (drop=applying):", str(ex)[:100])

time.sleep(20)
try:
    n2 = Beacon2(HOST, "admin", PASS)
    if n2.login():
        st = n2.get("mesh_status_web_app.cgi")
        print("root_info now:", st.get("root_info"))
        print("beacon_detail:", st.get("beacon_detail"))
    else:
        print("re-login failed (applying?)")
except Exception as ex:
    print("post-add read err:", str(ex)[:100])
print("DONE")

