"""Debug 195 OOB admin @ 18.1: which onboarding lever is live?
[1] full ?chk + getWorkMode + gatewayrdy + zerotouch status (raw, no session)
[2] plain web admin session (admin + sticker P) -> can it drive zerotouch writers?
[3] ?nonce variants: GET / POST no-body / POST userName=admin / POST username=admin
[4] if a nonce comes back -> encrypted L1 login in the same pass, then fire
    zerotouch AddBeacon->Beryl + pairing code + gmode=start (re-opens the search)
[5] Beryl onbd_code refresh + GL-layer watch start marks
Read-only except the final fire (guarded by actual L1 success)."""
import os, sys, json, time, base64, urllib.parse, hashlib
sys.path.insert(0, os.getcwd())
import requests, urllib3
urllib3.disable_warnings()
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64

IP = "192.168.18.1"
BASE = "https://" + IP
UA = "Dalvik/2.1.0 (Linux; U; Android 16; Build/BP2A.250605.031.A3)"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"

def raw(path, label, method="GET", data=None):
    try:
        if method == "GET":
            r = requests.get(BASE + path, verify=False, timeout=12, headers={"User-Agent": UA})
        else:
            r = requests.post(BASE + path, data=data, verify=False, timeout=12,
                              headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})
        print("  %-42s -> %d | %s" % (label + " " + path, r.status_code,
              r.text.split("\r\n\r\n", 1)[-1][:170].replace("\n", " ")))
        return r
    except Exception as e:
        print("  %-42s ERR %s" % (label + " " + path, str(e)[:70]))
        return None

print("== [1] raw OOB state @ 18.1 ==")
raw("/login_app.cgi?chk", "chk")
raw("/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", "workMode")
raw("/whw_gatewayrdy_status_app.cgi", "gatewayrdy")
raw("/whw_zerotouchonb_status_app.cgi", "zt status (raw)")

print("\n== [2] plain web admin session -> zerotouch writers ==")
w = Beacon2(IP, "admin", PW)
okw = False
try:
    okw = w.login()
except Exception as e:
    print("web login ERR", str(e)[:70])
print("web login(admin/P):", okw)
if okw:
    print("sid:", str(w.sid)[:14], "| token:", str(w.token)[:14])
    raw2 = None
    r = w.s.get(w.base + "/whw_zerotouchonb_status_app.cgi", timeout=12)
    print("  zt status (web) -> %d %s" % (r.status_code, r.text.split("\r\n\r\n",1)[-1][:170]))
    r = w.s.post(w.base + "/whw_zerotouchonb_app.cgi",
                 data="act=AddBeacon&BeaconSrn=%s&csrf_token=%s" % (BERYL_SRN, w.token), timeout=12)
    print("  zt AddBeacon (web) -> %d %s" % (r.status_code, r.text.split("\r\n\r\n",1)[-1][:170]))

print("\n== [3] ?nonce variants ==")
r = raw("/login_app.cgi?nonce", "nonce GET", "GET")
if r and "salt" in r.text:
    nonce_json = r.json()
else:
    r = raw("/login_app.cgi?nonce", "nonce POST no-body", "POST", "")
    try:
        nonce_json = r.json() if r and "salt" in r.text else None
    except Exception:
        nonce_json = None
if not nonce_json:
    r = raw("/login_app.cgi?nonce", "nonce POST userName=admin", "POST", "userName=admin")
    try:
        nonce_json = r.json() if r and "salt" in r.text else None
    except Exception:
        nonce_json = None
if not nonce_json:
    r = raw("/login_app.cgi?nonce", "nonce POST username=admin", "POST", "username=admin")
    try:
        nonce_json = r.json() if r and "salt" in r.text else None
    except Exception:
        nonce_json = None
print("nonce_json acquired:", bool(nonce_json))

if nonce_json:
    print("\n== [4] encrypted L1 login ==")
    s = requests.Session(); s.verify = False
    s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})
    ch = nonce_json
    ph = sha256_crypt(PW, ch["salt"])
    k = os.urandom(16); v = os.urandom(16)
    k64 = base64.b64encode(k).decode(); v64 = base64.b64encode(v).decode()
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(ph, safe=""), _url_b64(ch["nonce"]),
                  _url_b64(k64), _url_b64(v64)))
    ct = aes_cbc_encrypt(k, v, payload.encode())
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
    body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                        _url_b64(base64.b64encode(ck).decode()))
    r = s.post(BASE + "/login_app.cgi", data=body, timeout=15)
    try:
        d = r.json()
    except Exception:
        d = {"raw": r.text[:200]}
    print("L1:", json.dumps(d)[:220])
    if "sid" in d:
        s.cookies.set("sid", d["sid"])
        print("\n== [4b] fire join to Beryl ==")
        import gl_router as G
        def brpc(m, p=None):
            G.login("root", os.environ.get("GLPW", "__GLPW__"))
            chh = G.rpc("challenge", {"username": "root"})["result"]
            cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
            sidb = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
                ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
            return G.rpc("call", [sidb, "mesh", m] + ([p] if p is not None else [])).get("result")
        st = brpc("status", {})
        code = (st.get("onbd_code") or {}).get("code")
        print("Beryl onbd_code:", code)
        for lbl, act in (("AddBeacon->Beryl", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN),
                         ("pairing code", "act=JoinRoot&code=%s" % code) if code else ("skip-code", None),
                         ("zt start", "act=StartOnboarding")):
            if act:
                rr = s.post(BASE + "/whw_zerotouchonb_app.cgi", data=act + "&csrf_token=" + str(d.get("token","")),
                            timeout=15)
                print("  POST %s -> %d %s" % (lbl, rr.status_code,
                      rr.text.split("\r\n\r\n",1)[-1][:160]))
        rr = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=15)
        print("  zt gmode=start -> %d %s" % (rr.status_code, rr.text.split("\r\n\r\n",1)[-1][:160]))
        for i in range(6):
            time.sleep(6)
            rp = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=12)
            print("   poll%d: %s" % (i, rp.text.split("\r\n\r\n",1)[-1][:150]))
        from beryl_ssh import BerylSSH
        bb = BerylSSH()
        def bsh(cmd, t=30):
            try:
                rc, out, err = bb.run(cmd, timeout=t); return (out or "").strip()
            except Exception:
                return ""
        time.sleep(20)
        print("-- Beryl: i1905d RX(195) + gl-mesh + prplmesh --")
        print(bsh("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -4"))
        print(bsh("grep -aiE 'adding agent|add nodes|PRECONFIG' /var/log/gl-mesh | tail -6"))
        print(bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 300"))
        bb.close()
    else:
        print("!! no L1 sid")
else:
    print("!! no nonce from any variant -> L1 channel truly dark; need app-discovery or reset-again timing")
print("\nDONE")


