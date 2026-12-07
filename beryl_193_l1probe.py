"""Headless L1 probe on 193 using the QR-decoded keys:
 KY=__KY_193__, 1P=__PSK_1P__, admin/w5v7...
1) login_app.cgi ?nonce via GET and POST, different param names
2) websoc_session_web_app.cgi (the websocket session CGI from the app map)
3) re-fire zerotouch writers with key params attached
All read-only except the AddBeacon attempts (no-op ACKs so far, safe)."""
import sys, os, json, base64, re, urllib.parse, urllib.request, http.cookiejar
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.8.193"
KY, PSK = "__KY_193__", "__PSK_1P__"

s = requests = __import__("requests")
ses = s.Session(); ses.verify = False
base = "https://%s" % HOST

def enc_login(cgi, nonce_params):
    """Run the Beacon2-style encrypted login against cgi using nonce dict."""
    ch = nonce_params
    pw_hash = sha256_crypt(PASS, ch["salt"])
    key = os.urandom(16); iv = os.urandom(16)
    k64 = base64.b64encode(key).decode(); v64 = base64.b64encode(iv).decode()
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(pw_hash, safe=""), _url_b64(ch["nonce"]), _url_b64(k64), _url_b64(v64)))
    ct = aes_cbc_encrypt(key, iv, payload.encode())
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
    body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()), _url_b64(base64.b64encode(ck).decode()))
    r = ses.post(base + "/" + cgi, data=body, timeout=15)
    try:
        return r.json()
    except Exception:
        return {"_raw": r.text[:200], "code": r.status_code}

# 1) nonce shapes
for cgi in ["login_app.cgi", "websoc_session_web_app.cgi", "l1_app.cgi"]:
    for method, fn in [("GET", lambda c: ses.get(base + "/" + c + "?nonce", timeout=10)),
                       ("POST", lambda c: ses.post(base + "/" + c + "?nonce", data="userName=admin", timeout=10)),
                       ("POST-empty", lambda c: ses.post(base + "/" + c + "?nonce", timeout=10))]:
        try:
            r = fn(cgi)
            txt = r.text.strip()[:160]
            try:
                j = r.json()
                print("%s %-12s -> JSON keys=%s" % (cgi, method, list(j.keys())[:6]))
                if "pubkey" in j and "nonce" in j:
                    d = enc_login(cgi, j)
                    print("   encrypted login ->", json.dumps(d)[:150])
                    break
            except Exception:
                print("%s %-12s -> %s : %s" % (cgi, method, r.status_code, txt[:100]))
        except Exception as e:
            print("%s %-12s -> ERR %s" % (cgi, method, str(e)[:60]))
    print()

# 2) zerotouch writers with key params (web session)
web = Beacon2(HOST, "admin", PASS)
print("web login:", "OK" if web.login() else "FAIL")
if web.sid:
    tok = web.token or ""
    shapes = [
        "act=AddBeacon&BeaconSrn=ALCLB2PC0001",
        "act=AddBeacon&BeaconSrn=ALCLB2PC0001&L1Key=%s" % KY,
        "act=AddBeacon&BeaconSrn=ALCLB2PC0001&PreSharedKey=%s" % PSK,
        "act=AddBeacon&BeaconSrn=ALCLB2PC0001&Key=%s&PSK=%s" % (KY, PSK),
        "csrf_token=%s" % tok,
    ]
    for shp in shapes:
        try:
            r = web.s.post(base + "/whw_zerotouchonb_app.cgi",
                           data=shp + ("&" if "=" in shp and "csrf" not in shp else "") + ("csrf_token=%s" % tok if "csrf" not in shp else ""),
                           timeout=15)
            print("zt[%s] -> %s %s" % (shp[:48], r.status_code, r.text[:80]))
        except Exception as e:
            print("zt ERR", str(e)[:60])

# 3) zerotouch STATUS with keys (maybe get is ungated, revealing app-queue)
for q in ["?gmode=get", "?gmode=start"]:
    try:
        r = web.s.get(base + "/whw_zerotouchonb_status_app.cgi" + q, timeout=15)
        print("status", q, "->", r.status_code, r.text[:120])
    except Exception as e:
        print("status ERR", str(e)[:60])
print("DONE")



