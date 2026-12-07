import requests, warnings, json
warnings.filterwarnings("ignore")
import nokia_beacon2 as nb

HOST = "https://192.168.8.193"
b = nb.Beacon2("192.168.8.193", "admin", "__NOKIA_UI_PASS__")
d = b.login()
s = b.s; s.verify = False

# L1 login to get the full gated session
r = s.post(HOST + "/login_app.cgi", data="name=admin&pswd=__NOKIA_UI_PASS__&srip=", timeout=20)
try:
    j = r.json(); ck = "%s; %s" % (j["cookie"]["sid"], j["cookie"]["lsid"])
    print("L1 cookie:", ck[:40])
except Exception as e:
    ck = "sid=" + d.get("sid", "")
    print("enc cookie only:", ck[:40], "(L1 err:", str(e)[:50], ")")

H = {"Cookie": ck}
paths = [
    "/home-hub/networks/MAC_17/mesh",
    "/home-hub/networks/MAC_17/members",
    "/station-profiles/networks/MAC_17/member_profiles",
    "/device-management/devices/MAC_17/status",
    "/whw_zerotouchonb_status_app.cgi?gmode=get",
    "/websoc_session_app.cgi",
]
for p in paths:
    try:
        rr = s.get(HOST + p, headers=H, timeout=15)
        body = rr.text[:300].replace("\n", " ")
        print("\n=== %s -> %d (%dB) ===" % (p, rr.status_code, len(rr.text)))
        print("   ", body)
    except Exception as e:
        print("=== %s ERR: %s ===" % (p, str(e)[:60]))


