"""Replay the app's EXACT L1 login against 193 (plain name/pswd), then fire the
403-gated zerotouch writers WITH the minted whw_l1_session cookie.
Sequence (from the APK capture):
  GET  /login_app.cgi?chk
  POST /login_app.cgi   name=admin&pswd=__NOKIA_UI_PASS__&srip=   (plain)
  -> Set-Cookie: whw_l1_session=...
  then, carrying that cookie:
    POST /whw_zerotouchonb_app.cgi   act=AddBeacon&BeaconSrn=ALCLB2PC0001
    GET  /whw_zerotouchonb_status_app.cgi?gmode=start
    GET  /mesh_status_web_app.cgi  (is_rgwSerialNo)
"""
import os, sys, json
import requests, urllib3
urllib3.disable_warnings()

H = "192.168.8.193"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
BASE = "https://" + H
PW = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

s = requests.Session()
s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})

# 1) chk
r = s.get(BASE + "/login_app.cgi?chk", timeout=10)
print("chk ->", r.status_code, r.text[:200])

# 2) plain L1 login (the app's shape)
login = "name=admin&pswd=%s&srip=" % PW
r = s.post(BASE + "/login_app.cgi", data=login, timeout=10)
print("login ->", r.status_code, "Set-Cookie:", r.headers.get("Set-Cookie"))
print("login body:", r.text[:200])
l1 = r.headers.get("Set-Cookie", "")
print("L1 session cookie:", l1[:60] if l1 else "(none) -> app may use a different cookie name")

# 3) fire the 403 writers WITH whatever cookie the login set
for cgi, method, data, qs in [
    ("whw_zerotouchonb_app.cgi", "POST", "act=AddBeacon&BeaconSrn=ALCLB2PC0001", None),
    ("whw_zerotouchonb_status_app.cgi", "GET", None, "?gmode=start"),
    ("whw_zerotouchonb_status_app.cgi", "GET", None, "?gmode=get"),
]:
    try:
        url = BASE + "/" + cgi + (qs or "")
        rr = (s.post(url, data=data, timeout=10) if method == "POST"
              else s.get(url, timeout=10))
        print("%s %s -> %s | %s" % (method, cgi, rr.status_code, rr.text[:140]))
    except Exception as e:
        print(cgi, "ERR", str(e)[:70])

# 4) self-root state
try:
    rr = s.get(BASE + "/mesh_status_web_app.cgi", timeout=10)
    j = rr.json()
    print("is_rgwSerialNo:", json.dumps(j.get("is_rgwSerialNo"))[:160])
    print("root_info:", json.dumps(j.get("root_info"))[:160])
except Exception as e:
    print("mesh_status ERR", str(e)[:80])
print("DONE")

