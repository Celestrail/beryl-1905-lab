"""L1 zerotouch onboarding fire on 193 - the APP's actual code (from APK JS + beryl_193_l1zero archive).
Claim target = Beryl serial a2831544f5fdb6ed (no ALCL), alt = 195 ALCLB2A55934.
L1 session (login_app.cgi) not the 403-gated web session. All privileged POSTs logged [CODE]."""
import os, sys, time, json
import requests, urllib3
urllib3.disable_warnings()

H = "192.168.8.193"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
BASE = "https://" + H
PW = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
KY, PSK = "__KY_193__", "__PSK_1P__"      # 193's L1 keypair (from beryl_193_l1zero archive)
BERYL = "a2831544f5fdb6ed"
S195 = "ALCLB2A55934"

def code(m): print("[CODE] " + m)

s = requests.Session()
s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})

# 1) L1 login (the app shape) -> whw_l1_session cookie
r = s.get(BASE + "/login_app.cgi?chk", timeout=10)
print("chk ->", r.status_code, r.text[:150])
code("POST /login_app.cgi | name=admin&pswd=***&srip=  (L1 login)")
r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
sc = r.headers.get("Set-Cookie", "")
print("login ->", r.status_code, "| cookie:", sc[:70] or "(none)")
l1 = "whw_l1_session=" in sc
print("L1 session minted:", l1)

def post(cgi, body, label):
    code("POST /%s | %s" % (cgi, label))
    try:
        r = s.post(BASE + "/" + cgi, data=body, timeout=15)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:150]))
        return r
    except Exception as e:
        print("   err:", str(e)[:80]); return None

def get(cgi, qs):
    code("GET  /%s%s" % (cgi, qs))
    try:
        r = s.get(BASE + "/" + cgi + qs, timeout=15)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:150]))
        return r
    except Exception as e:
        print("   err:", str(e)[:80]); return None

# 2) The app's "onboard another root" - AddBeacon with Beryl serial (no ALCL), then 195
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL,
     "act=AddBeacon&BeaconSrn=" + BERYL + "  (Beryl, no ALCL)")
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % S195,
     "act=AddBeacon&BeaconSrn=" + S195 + "  (195)")
# L1Key/PreSharedKey variant (from the archive's l1zero attempts)
post("whw_zerotouchonb_app.cgi",
     "act=AddBeacon&BeaconSrn=%s&L1Key=%s&PreSharedKey=%s" % (BERYL, KY, PSK),
     "act=AddBeacon&BeaconSrn=" + BERYL + "&L1Key..&PreSharedKey..")

# 3) start + poll the zerotouch onboarding (app flow)
get("whw_zerotouchonb_status_app.cgi", "?gmode=start")
time.sleep(3)
for i in range(4):
    get("whw_zerotouchonb_status_app.cgi", "?gmode=poll")
    time.sleep(4)

# 4) self-root / workmode state after
try:
    r = s.get(BASE + "/mesh_status_web_app.cgi", timeout=15)
    j = r.json()
    print("\nis_rgwSerialNo:", json.dumps(j.get("is_rgwSerialNo"))[:160])
    print("root_info:", json.dumps(j.get("root_info"))[:160])
except Exception as e:
    print("mesh_status ERR", str(e)[:80])
try:
    r = s.get(BASE + "/whw_beacon_mode_app.cgi?getWorkMode", timeout=15)
    print("workMode:", json.dumps(r.json())[:120])
except Exception as e:
    print("workMode ERR", str(e)[:80])
print("\nDONE")



