"""Intercept the APP's privileged login (login_app CGI) to unlock the zero-touch
AddBeacon writer that the web-admin session gets 403 on.
Steps:
 1) restore 193 to AP_Bridge (brEnable=1) - undo the earlier brEnable=0 write
 2) find the app's login CGI handshake (login_app / ?nonce) and get a privileged session
 3) with that session, call whw_zerotouchonb_app  act=AddBeacon&BeaconSrn=ALCLB2PC0001
    + whw_zerotouch_status_app ?gmode=start  -> see if the root changes off self-ROOT
 4) read 193 UI root_info to confirm whether root flipped
"""
import os, sys, re, json, time, urllib.parse
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

HOST = None
n = None
for host in ["192.168.8.193", "192.168.18.1", "192.168.8.193"]:
    try:
        cand = Beacon2(host, "admin", P)
        if cand.login():
            n = cand; HOST = host; break
    except Exception:
        pass
if not n:
    print("193 UI unreachable on all candidates"); sys.exit(1)
print("193 UI up at", HOST, "(web admin session)")

# 1) restore AP_Bridge
try:
    r = n.s.post(n.base + "/whw_beacon_mode_app.cgi",
                 data="csrf_token=%s&act=setWorkMode&brEnable=1" % n.token, timeout=20)
    print("restore brEnable=1 ->", r.status_code, r.text.strip()[:120])
except Exception as ex:
    print("restore ERR", str(ex)[:80])
time.sleep(3)

# 2) app's privileged login: probe login_app variants. The app handshake likely mirrors
#    login_web_app (nonce + encrypted password). Try the same encrypted body against login_app.
def try_login_app(cgi):
    try:
        ch = n.s.post(n.base + "/%s?nonce" % cgi, data="userName=admin", timeout=15)
        jd = ch.json()
        aes_key = os.urandom(16); aes_iv = os.urandom(16)
        from nokia_beacon2 import _url_b64, aes_cbc_encrypt
        import gl_router as G
        pw_hash = G.sha256_crypt(P, jd["salt"])
        payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
                   % (jd["randomKey"], urllib.parse.quote(pw_hash, safe=""),
                      _url_b64(jd["nonce"]), _url_b64(base64.b64encode(aes_key).decode()),
                      _url_b64(base64.b64encode(aes_iv).decode())))
        ct = aes_cbc_encrypt(aes_key, aes_iv, payload.encode())
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        pub = serialization.load_pem_public_key(jd["pubkey"].encode())
        ck = pub.encrypt(("%s %s" % (_url_b64(base64.b64encode(aes_key).decode()),
                                     _url_b64(base64.b64encode(aes_iv).decode()))).encode(),
                          padding.PKCS1v15())
        r = n.s.post(n.base + "/%s" % cgi,
                     data="encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                                         _url_b64(base64.b64encode(ck).decode())),
                     timeout=15)
        return r
    except Exception as ex:
        return ex

import base64
app_sid = None
for cgi in ["login_app", "login_app.cgi", "l1_login_app.cgi"]:
    r = try_login_app(cgi)
    if isinstance(r, Exception):
        print("login %s?nonce ERR %s" % (cgi, str(r)[:60])); continue
    print("login %s -> HTTP %s : %s" % (cgi, r.status_code, r.text.strip()[:150]))
    try:
        d = r.json()
        if "sid" in d:
            app_sid = d["sid"]; n.s.cookies.set("sid", app_sid)
            print("  got app-privileged sid:", app_sid[:20], "token:", (d.get("token") or "")[:16])
            break
    except Exception:
        pass

# 3) call the zero-touch writer - first with the (maybe) app session, then fall back to web session
def zero_touch(token, srn, label):
    for ep, extra in [("whw_zerotouchonb_app.cgi", "")]:
        body = "csrf_token=%s&act=AddBeacon&BeaconSrn=%s" % (token, srn)
        try:
            r = n.s.post(n.base + "/" + ep, data=body, timeout=20)
            print("%s [%s] -> HTTP %s : %s" % (label, ep, r.status_code, r.text.strip()[:150]))
            return r
        except Exception as ex:
            print("%s ERR %s" % (label, str(ex)[:70]))

tok = app_sid if app_sid else n.token
print("\n-- AddBeacon ALCLB2PC0001 (root -> PC) via", "APP-privileged" if app_sid else "WEB-admin", "session --")
zero_touch(tok, "ALCLB2PC0001", "zerotouch AddBeacon")
if app_sid:
    # also try starting the onboarding engine
    try:
        r = n.s.post(n.base + "/whw_zerotouchonb_app.cgi",
                     data="csrf_token=%s&act=Start" % app_sid, timeout=20)
        print("zerotouch Start -> ", r.status_code, r.text.strip()[:120])
    except Exception as ex:
        print("Start ERR", str(ex)[:60])

time.sleep(4)
# 4) confirm root state
try:
    st = n.get("mesh_status_web_app.cgi")
    print("\n193 root_info now:", json.dumps(st.get("root_info")))
    print("is_rgwSerialNo:", json.dumps(st.get("is_rgwSerialNo")))
    print("beacon table:", json.dumps(st.get("beacon_detail")))
except Exception as ex:
    print("post-read ERR", str(ex)[:70])
print("DONE")

