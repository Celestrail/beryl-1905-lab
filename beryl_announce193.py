"""Run the 'nokia announce' via the PC's link to 193, then read 193's self-state + whether the PC is
193's LAN client. This is the 'trigger into client' before we pull the PC out so Beryl can snatch."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

# 193 reachable through the PC: .18.1 (its own mgmt subnet) preferred; .8.193 (Beryl bridge) fallback
host = None
for h in ["192.168.18.1", "192.168.8.193"]:
    try:
        n = Beacon2(h, "admin", PASS)
        if n.login():
            host = h
            break
    except Exception:
        continue

if host is None:
    print("193 management UI not reachable via PC right now (.18.1/.8.193 both down) -> "
          "193 already stopped serving mgmt (adopted/bridge state). Nothing to 'announce' from the UI; "
          "the move is just pulling the PC out of 193's LAN so it drops its client and re-parents.")
    print("DONE")
    sys.exit(0)

n = Beacon2(host, "admin", PASS)
n.login()
print("reached 193 via PC at", host)

# self-state BEFORE
try:
    print("workMode BEFORE:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    st = n.get("mesh_status_web_app.cgi")
    print("root_info BEFORE:", st.get("root_info"))
except Exception as ex:
    print("self-state ERR:", str(ex)[:80])

# is the PC a client of 193 (why it may hold root)?
try:
    cl = n.get("device_home_nw_client_status_web_app.cgi")
    s = json.dumps(cl)
    print("193 client count:", s.count("macAddress"), "| has PC (MAC_29):",
          "MAC_29" in s.lower().replace(":", ""))
    print("193 clients:", s[:400])
except Exception as ex:
    print("clients ERR:", str(ex)[:80])

# fire the 'nokia announce' = client/bridge-mode trigger (grounded UI payload)
try:
    r = n.s.post("https://%s/whw_beacon_mode_app_web_app.cgi" % host,
                 data="csrf_token=%s&act=setWorkMode&brEnable=1" % n.token, timeout=30)
    print("announce(brEnable=1) ->", r.status_code, r.text[:120])
except Exception as ex:
    print("announce err (drop=applying):", str(ex)[:90])

time.sleep(10)
try:
    n2 = Beacon2(host, "admin", PASS)
    if n2.login():
        print("workMode AFTER:", n2.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        print("root_info AFTER:", n2.get("mesh_status_web_app.cgi").get("root_info"))
except Exception as ex:
    print("after-read ERR:", str(ex)[:80])
print("DONE")


