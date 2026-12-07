"""Fire 193's client-mode trigger (the proven 195 path): POST whw_beacon_mode_app_web_app.cgi
with the UI's exact body (csrf + act=setWorkMode&brEnable=1). 193 is isolated (uplink out),
UI up at 18.1. Expect conn-drop while it applies; then poll workMode through ~120s."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.18.1"
n = Beacon2(HOST, "admin", PASS)
if not n.login():
    print("login FAILED:", n.login())
    sys.exit(1)

print("workMode BEFORE:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))

# UI-exact call: POST_CSRF with body = "act=setWorkMode&brEnable=1" (csrf appended by the client)
import urllib.parse
r = n.s.post(n.base + "/whw_beacon_mode_app_web_app.cgi",
             data="csrf_token=%s&act=setWorkMode&brEnable=1" % n.token,
             timeout=20)
print("trigger resp:", r.status_code, r.text[:200])

# poll: 193 may drop off 18.1 while applying; check every 15s for up to 120s
last = None
for i in range(8):
    time.sleep(15)
    try:
        r2 = n.s.get(n.base + "/", timeout=8)
        up = "UP"
    except Exception:
        up = "down"
    if up == "UP":
        # re-login if needed
        try:
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            line = "workMode=%s rgw=%s" % (wm, [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])])
        except Exception:
            line = "UP (session expired, mgmt alive)"
    else:
        line = "UI down (applying)"
    if line != last:
        print("[t+%3ds] %s" % ((i + 1) * 15, line))
        last = line
print("DONE - if it settled: 193 is in client/bridge posture, isolated. Now plug back into main net.")

