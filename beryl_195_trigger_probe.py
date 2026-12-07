"""Crack the 403 on 195's onboarding trigger. Authenticated L1 session (login_app, sticker P).
Dump: workmode, mesh_status, session cookies, and probe the candidate join triggers
(set_workmode to AP-bridge/joiner, mesh_web_app.cgi?add, zerotouch gmode=start, pbc).
Read-only where possible; only fire the 'join' after we see the correct mode.
"""
import os, json
import requests, urllib3
urllib3.disable_warnings()

H = "192.168.8.195"
BASE = "https://" + H
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
PW = os.environ.get("N195_P", "__PSK_CANDIDATE__")

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})

# login
s.get(BASE + "/login_app.cgi?chk", timeout=10)
r = s.post(BASE + "/login_app.cgi", data={"name": "admin", "pswd": PW, "srip": ""}, timeout=12)
print("login_app ->", r.status_code, "| body:", r.text[:150])
print("session cookies:", dict(s.cookies))
for k, v in s.cookies.items():
    print("  %-12s = %s" % (k, v[:24]))

def try_get(path):
    try:
        rr = s.get(BASE + path, timeout=12)
        return rr.status_code, rr.text[:220]
    except Exception as e:
        return -1, "ERR " + str(e)[:80]

def try_post(path, data):
    try:
        rr = s.post(BASE + path, data=data, timeout=12)
        return rr.status_code, rr.text[:220]
    except Exception as e:
        return -1, "ERR " + str(e)[:80]

print("\n== workmode ==")
code, txt = try_get("/whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
print(code, txt)

print("\n== mesh_status (root to join?) ==")
code, txt = try_get("/mesh_status_web_app.cgi")
print(code, txt)

print("\n== zerotouch onboarding status (get) ==")
code, txt = try_get("/whw_zerotouchonb_status_app.cgi?gmode=get")
print(code, txt)

print("\n== zerotouch onboarding status (start) ==")
code, txt = try_get("/whw_zerotouchonb_status_app.cgi?gmode=start")
print(code, txt)

print("\n== zerotouch onb APP (POST AddBeacon - 193 shape) ==")
code, txt = try_post("/whw_zerotouchonb_app.cgi", {"act": "AddBeacon", "BeaconSrn": ""})
print(code, txt)

print("\n== set_mesh_info (mesh_web_app.cgi?add) - the JOIN command ==")
# set_mesh_info needs a mesh SSID / root to join. Probe shape first (no data) to see the error contract.
code, txt = try_post("/mesh_web_app.cgi?add", {"ssid": "", "psk": ""})
print(code, txt)

print("\n== wps pbc ==")
code, txt = try_get("/wlan_config_web_app.cgi?pbc")
print(code, txt)

print("\n== wps connection status ==")
code, txt = try_get("/wlan_config_web_app.cgi?wps_status")
print(code, txt)

print("\n== capabilities (mesh/wps flags) ==")
code, txt = try_get("/capabilities_status_web_app.cgi")
print(code, txt[:400])
print("DONE-PROBE")

