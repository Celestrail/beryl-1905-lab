"""Last zerotouch probe with the CORRECT CGI names from the app map:
  whw_zerotouchonb_status_app.cgi (?gmode=get) + whw_zerotouchonb_app.cgi AddBeacon
  + login_app.cgi handshake (the app's privileged session) - record what's alive."""
import os, sys, json, time, urllib.parse, base64
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2, _url_b64, aes_cbc_encrypt
import gl_router as G
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

n = Beacon2("192.168.8.193", "admin", P)
if not n.login():
    print("193 login failed"); sys.exit(1)

def probe_get(ep):
    try:
        r = n.s.get(n.base + "/" + ep, timeout=15)
        print("GET %s -> %s : %s" % (ep, r.status_code, r.text.strip()[:200]))
    except Exception as ex:
        print("GET %s ERR %s" % (ep, str(ex)[:60]))

probe_get("whw_zerotouchonb_status_app.cgi?gmode=get")
probe_get("whw_zerotouchonb_status_app.cgi")

# the app's privileged login handshake against login_app.cgi (same encrypted scheme,
# but POSTing to login_app instead of login_web_app)
def try_login_app():
    try:
        ch = n.s.post(n.base + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
    except Exception as ex:
        print("login_app.cgi?nonce non-JSON/ERR:", str(ex)[:80]); return False
    pw = G.sha256_crypt(P, ch["salt"])
    k, v = os.urandom(16), os.urandom(16)
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(pw, safe=""), _url_b64(ch["nonce"]),
                  _url_b64(base64.b64encode(k).decode()), _url_b64(base64.b64encode(v).decode())))
    ct = aes_cbc_encrypt(k, v, payload.encode())
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (_url_b64(base64.b64encode(k).decode()),
                                 _url_b64(base64.b64encode(v).decode()))).encode(), padding.PKCS1v15())
    r = n.s.post(n.base + "/login_app.cgi",
                 data="encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                                    _url_b64(base64.b64encode(ck).decode())), timeout=15)
    print("login_app.cgi -> %s : %s" % (r.status_code, r.text.strip()[:160]))
    try:
        d = r.json()
        if "sid" in d:
            print("  PRIVILEGED SID:", d["sid"][:20], "| token:", (d.get("token") or "")[:16])
            n.s.cookies.set("sid", d["sid"])
            # retry AddBeacon with the privileged session
            time.sleep(1)
            r2 = n.s.post(n.base + "/whw_zerotouchonb_app.cgi",
                          data="csrf_token=%s&act=AddBeacon&BeaconSrn=ALCLB2PC0001" % d.get("token", ""),
                          timeout=20)
            print("privileged AddBeacon -> %s : %s" % (r2.status_code, r2.text.strip()[:160]))
            return True
    except Exception:
        pass
    return False

try_login_app()
print("DONE")

