"""Read 193's stored BSGS/EasyMesh code + live state via PC (18.1). This is 'the code' we need to
put into the root-announce so 193 accepts the PC as a legitimate superior and opens into client.
"""
import os, sys, json, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
host = None
n = None
for h in ["192.168.18.1", "192.168.8.193"]:
    try:
        c = Beacon2(h, "admin", PASS)
        if c.login():
            host, n = h, c
            break
    except Exception:
        pass
if n is None:
    print("193 UI not up on .18.1/.8.193 — cannot read code; try again after 193 settles.")
    sys.exit(0)
print("reached 193 at", host)

def g(ep):
    try:
        return n.get(ep)
    except Exception as e:
        return {"_err": str(e)[:80]}

print("\nworkMode:", g("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
st = g("mesh_status_web_app.cgi")
print("root_info:", st.get("root_info"))
print("beacon_detail:", st.get("beacon_detail"))
print("beaconEntries:", st.get("beaconEntries"))

# BSGS / EasyMesh / join-code endpoints (exact names from the bundle grep)
for ep in [
    "whw_beacon_mode_app_status_web_app.cgi?getOnboardStatus",
    "whw_beacon_mode_app_status_web_app.cgi?backhaulStatus",
    "whw_beacon_mode_app_status_web_app.cgi?onboardingStatus",
    "device_status_web_app.cgi?getroot",
    "wlan_config_status_web_app.cgi",
    "whw_beacon_mode_app_status_web_app.cgi?getPinNumber",
    "whw_beacon_mode_app_status_web_app.cgi?pincodenumber",
    "whw_beacon_mode_app_status_web_app.cgi?bsgs",
    "whw_beacon_mode_app_status_web_app.cgi?WPSKeyWord",
    "whw_beacon_mode_app_status_web_app.cgi?networkCode",
    "whw_beacon_mode_app_status_web_app.cgi?meshCode",
]:
    r = g(ep)
    s = json.dumps(r)
    if "_err" not in s:
        print("\n%s ->" % ep.split("?")[-1] if "?" in ep else ep, s[:400])

# dump the full beacon-mode status object (one call returns many fields incl. code)
print("\n=== full whw_beacon_mode_app_status ===")
print(json.dumps(g("whw_beacon_mode_app_status_web_app.cgi"), indent=1)[:1500])
print("DONE")

