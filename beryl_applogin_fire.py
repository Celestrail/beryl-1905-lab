"""nonce-RSA APP login on 193/195 -> 403-gated zerotouch writers un-gated -> AddBeacon(Beryl serial)
+ zeroTouchOnboardingStart, so the beacon answers Beryl's AP_AUTOCONFIGURATION_SEARCH. All [CODE]."""
import os, sys, time, json, base64, re, urllib.parse, urllib.request
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

BERYL = "a2831544f5fdb6ed"
PAIRS = [("193", "192.168.8.193", "__NOKIA_UI_PASS__"), ("195", "192.168.8.195", "__PSK_CANDIDATE__")]

def code(m): print("[CODE] " + m)

for tag, host, pw in PAIRS:
    print("\n================= %s @ %s =================" % (tag, host))
    app = Beacon2(host, "admin", pw)
    try:
        ch = app.s.post(app.base + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
        print("nonce: OK alg=%s salt=%s" % (ch.get("alg"), ch.get("salt", "")[:10]))
    except Exception as e:
        print("nonce ERR:", str(e)[:100]); continue
    pw_hash = sha256_crypt(pw, ch["salt"])
    aes_key = os.urandom(16); aes_iv = os.urandom(16)
    k64 = base64.b64encode(aes_key).decode(); v64 = base64.b64encode(aes_iv).decode()
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(pw_hash, safe=""), _url_b64(ch["nonce"]), _url_b64(k64), _url_b64(v64)))
    ct = aes_cbc_encrypt(aes_key, aes_iv, payload.encode())
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
    body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()), _url_b64(base64.b64encode(ck).decode()))
    code("%s POST /login_app.cgi | encrypted=1&ct=*** RSA-encrypted (nonce app login)" % tag)
    r = app.s.post(app.base + "/login_app.cgi", data=body, timeout=20)
    try:
        d = r.json()
    except Exception:
        d = {"raw": r.text[:200]}
    print("login_app ->", r.status_code, json.dumps(d)[:180])
    tok = d.get("token") or d.get("csrf_token") or ""
    if "sid" in d:
        app.s.cookies.set("sid", d["sid"])
        print("APP sid minted (L1 privileged session). token=%s..." % (tok[:10] or "(none)"))
    else:
        print("no sid in body; relying on Set-Cookie: %s" % (r.headers.get("Set-Cookie", "")[:70]))

    # fire the onboarding writers with the app session
    for body2, label in [
        ("act=AddBeacon&BeaconSrn=%s&csrf_token=%s" % (BERYL, tok), "AddBeacon Beryl(no-ALCL)"),
        ("act=AddBeacon&BeaconSrn=%s" % BERYL, "AddBeacon Beryl (no csrf)"),
    ]:
        code("%s POST /whw_zerotouchonb_app.cgi | %s" % (tag, label))
        try:
            rr = app.s.post(app.base + "/whw_zerotouchonb_app.cgi", data=body2, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:160]))
        except Exception as e:
            print("   err:", str(e)[:80])
    for gm in ("start", "poll", "poll"):
        code("%s GET /whw_zerotouchonb_status_app.cgi?gmode=%s" % (tag, gm))
        try:
            rr = app.s.get(app.base + "/whw_zerotouchonb_status_app.cgi?gmode=%s" % gm, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:160]))
        except Exception as e:
            print("   err:", str(e)[:80])
        time.sleep(3)
    # root view now
    try:
        ms = app.s.get(app.base + "/mesh_status_web_app.cgi", timeout=15).json()
        print("%s root_info NOW: %s | is_rgwSerialNo: %s" % (
            tag, json.dumps(ms.get("root_info"))[:150], json.dumps(ms.get("is_rgwSerialNo"))[:100]))
    except Exception as e:
        print("%s mesh_status ERR %s" % (tag, str(e)[:70]))

print("\nDONE")


