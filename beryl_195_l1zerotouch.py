"""195 L1 APP-CHANNEL login (the recipe this session already solved for 193:
beryl_193_l1login.py). No nonce, no encryption:
  GET  /login_app.cgi?chk
  POST /login_app.cgi  name=admin&pswd=<CREDENTIAL KEY>&srip=
  -> Set-Cookie: whw_l1_session=...
Then fire 195's OWN zerotouch onboarding start so its i1905d agent boots into a
join scan toward Beryl (the genuine trigger no spoof can fake):
  GET /whw_zerotouchonb_status_app.cgi?gmode=start
  GET /whw_zerotouchonb_status_app.cgi?gmode=get
pswd candidates, in order: (KY) WiFi key, sticker (P), empty. ONE pass each, stop after 2 fails total.
Run from PC: we ARE on Beryl's br-lan (8.227); 195 UI is on 443 (80 was never up).
"""
import os, sys, json, time
import requests, urllib3
urllib3.disable_warnings()

H = "192.168.8.195"
BASE = "https://" + H
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"

# reachability first (443, not 80!)
s0 = requests.Session(); s0.verify = False
try:
    r0 = s0.get(BASE + "/login_app.cgi?chk", timeout=12, headers={"User-Agent": UA})
    print("REACH 195:443 chk ->", r0.status_code, r0.text[:160])
except Exception as e:
    print("PC CANNOT REACH 195:443:", str(e)[:120])
    print("(fall back: drive the same CGIs from Beryl via curl -k https://192.168.8.195)")
    sys.exit(2)

def l1_try(pswd):
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                      "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})
    try:
        chk = s.get(BASE + "/login_app.cgi?chk", timeout=10)
        print("  chk:", chk.status_code, chk.text[:120])
    except Exception as e:
        print("  chk ERR", str(e)[:80])
    r = s.post(BASE + "/login_app.cgi", data={"name": "admin", "pswd": pswd, "srip": ""}, timeout=12)
    l1 = r.headers.get("Set-Cookie", "")
    print("  login_app ->", r.status_code, "| Set-Cookie:", (l1[:80] + "...") if len(l1) > 80 else (l1 or "(none)"))
    print("  body:", r.text[:200])
    ok = ("whw_l1_session" in l1) or (r.status_code == 200 and "fail" not in r.text.lower() and "invalid" not in r.text.lower())
    return s, ok

PWDS = [("KY-wifikey", os.environ.get("N195_KY", "__WIFI_KEY_195__")),
        ("sticker-P", os.environ.get("N195_P", "__PSK_CANDIDATE__"))]
sess = None
for label, pw in PWDS:
    print("== L1 login pswd=%s [%s] ==" % (label, pw))
    sess, ok = l1_try(pw)
    if ok:
        print(">>> L1 SESSION MINTED with pswd=%s (%s)" % (pw, label))
        break
    if label == "sticker-P":
        print(">>> both L1 pswd candidates failed. STOP - no more credential attempts.")
        sys.exit(3)

# --- fire 195's zerotouch onboarding start (boots its i1905d join agent) ---
for cgi, qs in [("/whw_zerotouchonb_status_app.cgi", "?gmode=start"),
                ("/whw_zerotouchonb_status_app.cgi", "?gmode=get")]:
    try:
        rr = sess.get(BASE + cgi + qs, timeout=12)
        print("%s -> %s | %s" % (cgi + qs, rr.status_code, rr.text[:200]))
    except Exception as e:
        print(cgi, "ERR", str(e)[:80])
# mesh status: is 195 in joiner state now?
try:
    ms = sess.get(BASE + "/mesh_status_web_app.cgi", timeout=12).json()
    print("mesh_status: is_rgwSerialNo=", json.dumps(ms.get("is_rgwSerialNo"))[:120],
          "| root_info=", json.dumps(ms.get("root_info"))[:120])
except Exception as e:
    print("mesh_status ERR", str(e)[:80])

print(">>> 195 onboarding START fired. NOW watch Beryl for the genuine join.")
time.sleep(2)
print("WATCH: on Beryl -> i1905d 'RX src: e0:1f' + gl-mesh 'PRECONFIG-CANDIDATE authorized' / scan finished / wpslist flip.")
print("DONE-L1")


