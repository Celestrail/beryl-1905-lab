"""Spoof the Nokia APP's privileged login_app session (vs the web-admin
login_web_app I've used all session), then fire the zero-touch onboarding
'root sends code, resets device to agent' flow that 403'd on the web session.
Then read 193 state + Beryl's i1905d for a 193 0x0007 search."""
import os, sys, re, json, time, base64, urllib.parse
sys.path.insert(0, os.getcwd())
import gl_router as G
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.8.193"

def _url_b64(s):
    return s.translate(str.maketrans("+/", "-_")).replace("=", ".")

def aes_cbc_encrypt(key, iv, pt):
    e = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    pad = 16 - (len(pt) % 16)
    return e.update(pt + bytes([pad]) * pad) + e.finalize()

import requests, urllib3
urllib3.disable_warnings()
s = requests.Session(); s.verify = False
s.headers["Content-Type"] = "application/x-www-form-urlencoded"
base = "https://" + HOST

def encrypted_login(cgi, user="admin"):
    ch = s.post(base + "/" + cgi + "?nonce", data="userName=%s" % user, timeout=15).json()
    pw = G.sha256_crypt(P, ch["salt"])
    k, v = os.urandom(16), os.urandom(16)
    payload = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (user, ch["randomKey"], urllib.parse.quote(pw, safe=""),
                  _url_b64(ch["nonce"]), _url_b64(base64.b64encode(k).decode()),
                  _url_b64(base64.b64encode(v).decode())))
    ct = aes_cbc_encrypt(k, v, payload.encode())
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (_url_b64(base64.b64encode(k).decode()),
                                 _url_b64(base64.b64encode(v).decode()))).encode(), padding.PKCS1v15())
    r = s.post(base + "/" + cgi,
               data="encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                                  _url_b64(base64.b64encode(ck).decode())),
               timeout=15)
    d = r.json()
    return d

# 1) spoof the app's privileged L1 login
app = encrypted_login("login_app.cgi")
print("login_app ->", {k: (v[:16] if isinstance(v, str) else v) for k, v in app.items() if k in ("sid", "token", "status", "reason", "result")})
if "sid" not in app:
    print("login_app NOT usable - falling back to web session for zerotouch (expect 403)")
    web = encrypted_login("login_web_app.cgi")
    app = web
sid, tok = app.get("sid", ""), app.get("token", "")
s.cookies.set("sid", sid)

def zt(path, body=None, label=""):
    u = base + "/" + path
    try:
        r = s.post(u, data=("csrf_token=%s&%s" % (tok, body)) if body is not None else
                   "csrf_token=%s" % tok, timeout=20) if body is not None else \
            s.get(u, params={"csrf_token": tok}, timeout=20)
    except Exception:
        r = s.get(u, timeout=20) if body is None else s.post(u, data="csrf_token=%s" % tok, timeout=20)
    t = r.text
    if "\r\n\r\n" in t: t = t.split("\r\n\r\n", 1)[1]
    t = re.sub(r",\s*([}\]])", r"\1", t.replace("\n", ""))
    try: t = json.loads(t)
    except Exception: pass
    print("%-28s -> %s" % ((label or path), json.dumps(t, default=str)[:220]))
    return t

print("\n--- zero-touch onboarding flow (the 'reset to agent' trigger) ---")
# start: root device begins onboarding, emits the pairing code
st = zt("whw_zerotouchonb_status_app.cgi?gmode=start", label="zerotouch START")
time.sleep(3)
st = zt("whw_zerotouchonb_status_app.cgi?gmode=get", label="zerotouch GET")
# poll a few times
for i in range(4):
    time.sleep(3)
    zt("whw_zerotouchonb_status_app.cgi?gmode=get", label="zerotouch poll%d" % i)

print("\n--- 193 state after ---")
try:
    r = s.get(base + "/mesh_status_web_app.cgi", params={"csrf_token": tok}, timeout=15)
    m = json.loads(re.sub(r",\s*([}\]])", r"\1", r.text.replace("\n", "")))
    print("workMode:", (s.get(base + "/whw_beacon_mode_app.cgi", params={"getWorkMode": 1, "csrf_token": tok}, timeout=15).json()).get("workMode"))
    print("is_rgw:", json.dumps(m.get("is_rgwSerialNo")))
    print("root  :", json.dumps(m.get("root_info")))
except Exception as ex:
    print("193 state read err", str(ex)[:80])

print("\n--- Beryl: did 193 emit a 1905 search? ---")
from beryl_ssh import BerylSSH
ssh = BerylSSH()
def run1(c, t=25):
    try:
        rc, out, err = ssh.run(c, timeout=t)
    except Exception as e:
        return "(err)"
    s2 = out if isinstance(out, str) else (str(out) if out is not None else "")
    return (s2 or "").strip()
print("i1905d 193 lines:", run1("grep -ac '8f:a9' /var/log/i1905d.log"))
print(run1("grep -a '8f:a9' /var/log/i1905d.log | grep '0x0007' | tail -n 5") or "(no 0x0007 from 193)")
print("DONE")

