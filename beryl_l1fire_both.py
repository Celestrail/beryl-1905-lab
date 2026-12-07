"""L1-app-session zerotouch fire on BOTH beacons (8.193 + 8.195), claim target Beryl serial.
The app's privileged path: GET login_app.cgi?chk -> POST login_app.cgi (name/pswd/srip) ->
whw_l1_session cookie -> fire AddBeacon + start/poll with that cookie. All privileged [CODE]."""
import os, sys, time, json
import requests, urllib3
urllib3.disable_warnings()

BERYL = "a2831544f5fdb6ed"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
PAIRS = [
    ("193", "192.168.8.193", "__NOKIA_UI_PASS__"),
    ("195", "192.168.8.195", "__PSK_CANDIDATE__"),
]

def code(tag, m): print("[CODE:%s] " % tag + m)

for tag, ip, pw in PAIRS:
    print("\n=========== %s @ %s ===========" % (tag, ip))
    s = requests.Session(); s.verify = False
    s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                      "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})
    BASE = "https://" + ip
    try:
        r = s.get(BASE + "/login_app.cgi?chk", timeout=12)
        print("chk -> %d %s" % (r.status_code, r.text[:160]))
        code(tag, "POST /login_app.cgi | name=admin&pswd=***&srip=  (L1 login)")
        r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % pw, timeout=12)
        sc = r.headers.get("Set-Cookie", "")
        print("login -> %d | Set-Cookie: %s | body: %s" % (r.status_code, sc[:70] or "(none)", r.text[:120]))
        has_l1 = "whw_l1_session" in sc
        print("L1 session minted:", has_l1)
    except Exception as e:
        print("login ERR:", str(e)[:100]); continue

    for body, label in [
        ("act=AddBeacon&BeaconSrn=%s" % BERYL, "AddBeacon Beryl(no-ALCL)"),
        ("act=SetWorkMode&workMode=AP_Bridge", "SetWorkMode AP_Bridge (L1)"),
    ]:
        code(tag, "POST /whw_zerotouchonb_app.cgi | %s" % label)
        try:
            rr = s.post(BASE + "/whw_zerotouchonb_app.cgi", data=body, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:140]))
        except Exception as e:
            print("   err:", str(e)[:80])

    for gmode in ("get", "start"):
        code(tag, "GET /whw_zerotouchonb_status_app.cgi?gmode=%s" % gmode)
        try:
            rr = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=%s" % gmode, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:140]))
        except Exception as e:
            print("   err:", str(e)[:80])
        time.sleep(2)
    for i in range(3):
        code(tag, "GET /whw_zerotouchonb_status_app.cgi?gmode=poll")
        try:
            rr = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:140]))
        except Exception as e:
            print("   err:", str(e)[:80])
        time.sleep(3)
    # confirm root-view shifted?
    try:
        rr = s.get(BASE + "/mesh_status_web_app.cgi", timeout=15)
        j = rr.json()
        print("root_info NOW:", json.dumps(j.get("root_info"))[:160])
        print("is_rgwSerialNo NOW:", json.dumps(j.get("is_rgwSerialNo"))[:120])
    except Exception as e:
        print("mesh_status ERR", str(e)[:70])

print("\nDONE - retrigger Beryl scan next")


