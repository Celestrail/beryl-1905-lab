"""195 login, FINAL variant: nohash=1 PLAIN fields (bundle non-compliant branch) + RSA-encrypted wrap.
   form: userhash=admin & RandomKeyhash=<randomKey plain> & response=<urlenc(password)>
         & nonce=<b64url(nonce)> & enckey=<b64url(16B)>& enciv=<b64url(16B)>& nohash=1& hPassword=
   wrap: encrypted=1&ct=<b64url(AESCBC-PKCS7(form))>&ck=<b64url_esc(b64(RSA-PKCS1v15(b64(k)+' '+b64(iv))))>
   -> POST login_web_app.cgi with cookie jar.
   If accepted: read workmode, fire ?pbc, trigger Beryl onboarding, watch 2 min.
   ONE attempt. After this: 195 credential attempts are DONE.
"""
import os, sys, json, time, hashlib, base64, secrets, urllib.parse
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.asymmetric import padding as asym_pad
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend

USER = "admin"
PASS = os.environ.get("N195PASS", "__PSK_CANDIDATE__")   # sticker

b = BerylSSH()
def c(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception:
        return ""

def b64(d): return base64.b64encode(d).decode()
def b64url_esc(s): return s.replace("+","-").replace("/","_").replace("=",".")

nz = json.loads(c("curl -sk -m 15 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null", t=25))
nonce, rk = nz["nonce"], nz.get("randomKey","")
print("nonce=%s... randomKey=%r" % (nonce[:16], rk))

# plain nohash=1 fields
form = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s"
        "&enckey=%s&enciv=%s&nohash=1&hPassword=") % (
    USER, rk, urllib.parse.quote(PASS, safe=""), b64url_esc(nonce),
    b64url_esc(b64(secrets.token_bytes(16))), b64url_esc(b64(secrets.token_bytes(16))))

# RSA-encrypted wrap (crypto_page.encrypt / encrypt_post_data)
key = secrets.token_bytes(16); iv = secrets.token_bytes(16)
cx = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
enc = cx.encryptor(); pd = padding.PKCS7(128).padder()
pb = pd.update(form.encode()) + pd.finalize()
ctb = enc.update(pb) + enc.finalize()
ct = base64.urlsafe_b64encode(ctb).decode()          # sjcl codec.base64url
ck = b64url_esc(b64(serialization.load_pem_public_key(nz["pubkey"].encode(), backend=default_backend())
                    .encrypt((b64(key) + " " + b64(iv)).encode(), asym_pad.PKCS1v15())))
post = "encrypted=1&ct=%s&ck=%s" % (ct, ck)
print("post len=%d" % len(post))

cj = "/tmp/_cj195n"
c("rm -f %s" % cj, t=10)
c("cat > /tmp/_l195n <<'EOF'\n%s\nEOF" % post, t=15)
lr = c("curl -sk -m 20 -c %s -b %s -H 'Content-Type:application/x-www-form-urlencoded' "
       "-d @/tmp/_l195n 'https://192.168.8.195/login_web_app.cgi' 2>/dev/null" % (cj, cj), t=30)
print("login resp:", lr[:400])
ok = lr and "failurecount" not in lr and "default password" not in lr.lower() and "Bad request" not in lr

if not ok:
    print("\n>>> nohash=1 plain variant rejected too. 195 CREDENTIAL ATTEMPTS DONE (all variants exhausted).")
    print("Beryl onbd_code for the Nokia-app route:", json.dumps(_code()) if False else "(read next)")
    try:
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge",{"username":"root"})["result"]
        cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        sid = G.rpc("login",{"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        print("Beryl onbd_code now:", json.dumps(G.rpc("call",[sid,"mesh","get_onbd_code",{}]).get("result")))
    except Exception as e:
        print("code read exc:", str(e)[:80])
    b.close(); print("DONE-STOP"); sys.exit(0)

print("\n>>> LOGIN OK (nohash=1 plain). Driving 195's onboarding:")
wm = c("curl -sk -m 15 -b %s 'https://192.168.8.195/whw_beacon_mode_app_status_web_app.cgi?getWorkMode' 2>/dev/null" % cj, t=25)
print("workmode:", wm[:300])
pbc = c("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
print("pbc:", pbc[:300])

def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge",{"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login",{"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])).get("result")
try: print("beryl trigger_onbd_scan ->", brpc("trigger_onbd_scan", {}))
except Exception as e: print("trigger exc:", str(e)[:70])
mk_i = int(c("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_m = int(c("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
seen = 0
for i in range(24):
    time.sleep(5)
    rx = c("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f'" % mk_i, t=12)
    gl = c("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|scan|topolog|join'" % mk_m, t=12)
    if rx:
        seen += 1
        print("[%2ds] i1905d RX(195): %s" % (5*(i+1), rx[-300:]))
    if gl: print("[%2ds] gl-mesh: %s" % (5*(i+1), gl[-400:]))
    mk_i = int(c("wc -l < /var/log/i1905d.log 2>/dev/null", t=12) or mk_i)
    mk_m = int(c("wc -l < /var/log/gl-mesh 2>/dev/null", t=12) or mk_m)
print("wpslist:", json.dumps(brpc("get_wps_status", {}))[:400])
print("genuine 195 frames seen: %d" % seen)
b.close()
print("DONE")


