"""Second L1-attempt: capture sid/lsid from login_app.cgi Set-Cookie,
attach them, and re-fire the zerotouch writers + status + mesh_status.
"""
import os, sys, json, re
import requests, urllib3
urllib3.disable_warnings()

H = "192.168.8.193"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
BASE = "https://" + H
PW = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded"})

r = s.get(BASE + "/login_app.cgi?chk", timeout=10)
print("chk ->", r.status_code)
r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
sc = r.headers.get("Set-Cookie", "")
print("Set-Cookie:", sc[:150])
# build cookie header from Set-Cookie (name=value pairs only)
pairs = []
for part in sc.split(","):
    kv = part.split(";")[0].strip()
    if "=" in kv:
        pairs.append(kv)
cookie_hdr = "; ".join(pairs)
s.headers["Cookie"] = cookie_hdr
print("attached cookie:", cookie_hdr)

for cgi, method, data, qs in [
    ("whw_zerotouchonb_app.cgi", "POST", "act=AddBeacon&BeaconSrn=ALCLB2PC0001", None),
    ("whw_zerotouchonb_status_app.cgi", "GET", None, "?gmode=start"),
    ("whw_zerotouchonb_status_app.cgi", "GET", None, "?gmode=get"),
    ("whw_zerotouchonb_status_app.cgi", "GET", None, "?gmode=poll"),
    ("whw_beacon_mode_app.cgi", "GET", None, "?getWorkMode"),
    ("device_name_status_app.cgi", "GET", None, "?gmode=all"),
    ("wlan_list_app.cgi", "GET", None, None),
]:
    try:
        url = BASE + "/" + cgi + (qs or "")
        rr = (s.post(url, data=data, timeout=10) if method == "POST" else s.get(url, timeout=10))
        print("%s %s%s -> %d | %s" % (method, cgi, qs or "", rr.status_code, rr.text[:140]))
    except Exception as e:
        print(cgi, "ERR", str(e)[:70])

try:
    rr = s.get(BASE + "/mesh_status_web_app.cgi", timeout=10)
    j = json.loads(rr.text)
    print("is_rgwSerialNo:", json.dumps(j.get("is_rgwSerialNo"))[:160])
except Exception as e:
    print("mesh_status ERR", str(e)[:80])
print("DONE")

