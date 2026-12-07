"""Add 195 (serial ALCLB2A55934) into 193's Nokia mesh -> cluster rooted at 195 (uplink side).
Steps: neighbor scan (neighboring_AP_web_app.cgi) -> add (mesh_web_app.cgi?add, SerialNumber=...)
-> re-read mesh_status. UI-verified payload shapes; 18.1 reachable.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
SERIAL195 = "ALCLB2A55934"   # Beryl-adopted beacon (MAC MAC_24)
SERIAL193 = "ALCLB2B28282"   # us

n = Beacon2("192.168.18.1", "admin", PASS)
print("login 18.1:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)

# 1) neighbor scan: does 193 see 195?
try:
    nb = n.get("neighboring_AP_web_app.cgi")
    s = json.dumps(nb)
    print("neighboring_AP raw (trunc):", s[:600])
    print("195 visible to 193:", SERIAL195 in s or "b3:81" in s.lower() or "ALCLB2A55934" in s)
except Exception as ex:
    print("neighboring_AP ERR:", str(ex)[:120])

# 2) add 195 to 193's mesh (UI-verified: POST csrf + SerialNumber=)
try:
    r = n.s.post("https://192.168.18.1/mesh_web_app.cgi?add",
                 data="csrf_token=%s&SerialNumber=%s" % (n.token, SERIAL195), timeout=45)
    print("mesh add resp:", r.status_code, r.text[:200])
except Exception as ex:
    print("mesh add POST err (connection may have dropped = applying):", str(ex)[:120])

# 3) re-read mesh state (UI may be mid-change)
import time
time.sleep(20)
try:
    n2 = Beacon2("192.168.18.1", "admin", PASS)
    if n2.login():
        st = n2.get("mesh_status_web_app.cgi")
        print("root_info now:", st.get("root_info"))
        print("beacon_detail now:", st.get("beacon_detail"))
        print("beaconEntries now:", st.get("beaconEntries"))
    else:
        print("UI up, admin login failed post-add (state change?)")
except Exception as ex:
    print("post-add read err:", str(ex)[:100])
print("DONE")


