"""Drive 195's GENUINE join: encrypted-login into 195's admin UI, then fire its WPS-PBC.
All HTTPS from Beryl (L2-reaches 8.195). PC is NAT-cut.
The 195 login uses: nonce -> AES-CBC form -> RSA pubkey wrap -> POST -> session cookie.
"""
import os, sys, json, time, hashlib, base64, secrets, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.asymmetric import padding as asym_pad
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend

USER = os.environ.get("N195USER", "admin")
PASS = os.environ.get("N195PASS", "admin")

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

# ---- step 1: fetch 195 nonce from Beryl ----
print("== [1] 195 nonce ==")
nzraw = bsh("curl -sk -m 15 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null", t=25)
print("raw:", nzraw[:300])
nz = json.loads(nzraw)
nonce = nz["nonce"]
randomKey = nz.get("randomKey", "")
pubkey_pem = nz.get("pubkey", "")
print("nonce len=%d randomKey=%s pubkey_present=%s" % (len(nonce), randomKey, bool(pubkey_pem)))

# ---- crypto helpers matching the bundle ----
def b64(d): return base64.b64encode(d).decode()
def b64url_esc(s):  # e(): standard b64 -> + - , / _ , = .
    return s.replace("+","-").replace("/","_").replace("=",".")
def sha256url(a, b):  # base64url_escape(base64(sha256(a+":"+b)))
    return b64url_esc(b64(hashlib.sha256(("%s:%s" % (a, b)).encode()).digest()))
def b64url_nopad(d):  # sjcl codec.base64url: - and _ with = padding
    return base64.urlsafe_b64encode(d).decode()

# compute form values
P = b64(hashlib.sha256(("%s:%s" % (USER, PASS)).encode()).digest())
ue = sha256url(P, nonce)
se = sha256url(USER, nonce)
ye = sha256url(randomKey, nonce)
nonce_esc = b64url_esc(nonce)
rnd_key = secrets.token_bytes(16)
rnd_iv  = secrets.token_bytes(16)
enckey = b64url_esc(b64(rnd_key))
enciv  = b64url_esc(b64(rnd_iv))

form = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s"
        "&enckey=%s&enciv=%s&nohash=0&hPassword=") % (se, ye, ue, nonce_esc, enckey, enciv)
print("form (first 80):", form[:80])

# ---- AES-CBC encrypt the form with a FRESH random key/iv (the "U"/"W" in the bundle) ----
aes_key = secrets.token_bytes(16)
aes_iv  = secrets.token_bytes(16)
cipher = Cipher(algorithms.AES(aes_key), modes.CBC(aes_iv), backend=default_backend())
enc = cipher.encryptor()
padd = padding.PKCS7(128).padder()
padded = padd.update(form.encode()) + padd.finalize()
ct_bytes = enc.update(padded) + enc.finalize()
ct = b64url_nopad(ct_bytes)  # sjcl base64url with = padding

# RSA-encrypt "b64(aes_key) + ' ' + b64(aes_iv)" with the server pubkey
keyiv_str = b64(aes_key) + " " + b64(aes_iv)
pubkey = serialization.load_pem_public_key(pubkey_pem.encode(), backend=default_backend())
rsa_ct = pubkey.encrypt(keyiv_str.encode(), asym_pad.PKCS1v15())
ck = b64url_esc(b64(rsa_ct))  # e(RSA_ct_b64)

post_body = "encrypted=1&ct=%s&ck=%s" % (ct, ck)
print("post_body len=%d" % len(post_body))

# ---- step 2: POST login to 195 via Beryl curl ----
print("== [2] 195 login POST ==")
cj = "/tmp/_cj195"
bsh("rm -f %s" % cj)
# write body to file on Beryl to avoid shell quoting
bsh("cat > /tmp/_l195 <<'EOF'\n%s\nEOF" % post_body)
login_resp = bsh(
    "curl -sk -m 20 -c %s -H 'Content-Type:application/x-www-form-urlencoded' "
    "-d @/tmp/_l195 'https://192.168.8.195/login_web_app.cgi' 2>/dev/null" % cj, t=30)
print("login resp:", login_resp[:300])

# ---- step 3: verify session + fire PBC ----
print("== [3] fire 195 WPS-PBC ==")
pbc = bsh("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
print("pbc:", pbc[:300])
# also query mesh status
mst = bsh("curl -sk -m 15 -b %s 'https://192.168.8.195/mesh_status_web_app.cgi' 2>/dev/null" % cj, t=25)
print("mesh_status:", mst[:300])

# ---- step 4: Beryl onboarding window ----
print("== [4] BERYL onboarding + watch ==")
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge",{"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login",{"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])).get("result")

try: print("trigger_onbd_scan ->", brpc("trigger_onbd_scan",{}))
except Exception as e: print("trigger exc:", str(e)[:80])
code = brpc("get_onbd_code",{})
print("onbd_code:", json.dumps(code))

# baseline markers
mk_i = int(bsh("wc -l < /var/log/i1905d.log") or 0)
mk_m = int(bsh("wc -l < /var/log/gl-mesh") or 0)
print("watching 60s...")
for i in range(12):
    time.sleep(5)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f\\|RX src: ac:8f'" % mk_i, t=10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|onboard|join|scan (started|finished)|topolog'" % mk_m, t=10)
    if rx: print("[%2ds] i1905d RX: %s" % (5*(i+1), rx[:300]))
    if gl: print("[%2ds] gl-mesh:  %s" % (5*(i+1), gl[:300]))
    # update markers
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=10) or mk_i)
    mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null", t=10) or mk_m)
w = brpc("get_wps_status",{})
print("wpslist:", json.dumps(w)[:400])
b.close()
print("PBC-DRIVE-2 DONE")

