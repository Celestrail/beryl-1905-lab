"""195 login variant 2: nohash=1 PLAIN fields, RSA-encrypted (bundle's hashFlag!=1 branch).
Form: userhash=<username plain>&RandomKeyhash=<randomKey plain>&response=<urlenc(password)>
      &nonce=<b64url(nonce)>&enckey=<b64url(rnd16)>&enciv=<b64url(rnd16)>&nohash=1&hPassword=
Then encrypt: encrypted=1&ct=<b64url(AESCBC-PKCS7(form))>&ck=<b64url_esc(b64(RSA_PKCS1v15(b64(key)+' '+b64(iv))))>
On success: read workmode, fire ?pbc, trigger Beryl onboarding, watch 120s.
ONE attempt only - failurecount is at 14.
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
PASS = os.environ.get("N195PASS", "__PSK_CANDIDATE__")

b = BerylSSH()
def bsh(cmd, t=30):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [A] 195 open JSON flags (WPS/mesh capability) ==")
print(bsh("curl -sk -m 15 'https://192.168.8.195/main_web_app.cgi' 2>/dev/null | tr ',' '\\n' | grep -iE 'wps|mesh|bridge|onboard|mode' | head -30", t=25))

print("\n== [B] nonce ==")
nz = json.loads(bsh("curl -sk -m 15 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null", t=25))
nonce, rk = nz["nonce"], nz.get("randomKey","")
print("nonce=%s randomKey=%s" % (nonce[:24], rk))

def b64(d): return base64.b64encode(d).decode()
def b64url_esc(s): return s.replace("+","-").replace("/","_").replace("=",".")

# nohash=1 PLAIN fields
enckey = secrets.token_bytes(16)
enciv  = secrets.token_bytes(16)
form = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s"
        "&enckey=%s&enciv=%s&nohash=1&hPassword=") % (
        USER, rk, urllib.parse.quote(PASS, safe=""), b64url_esc(nonce),
        b64url_esc(b64(enckey)), b64url_esc(b64(enciv)))

# RSA-encrypt "b64(enckey) + ' ' + b64(enciv)"
keyiv = b64(enckey) + " " + b64(enciv)
pub = serialization.load_pem_public_key(nz["pubkey"].encode(), backend=default_backend())
rsa_ct = pub.encrypt(keyiv.encode(), asym_pad.PKCS1v15())
ciph = Cipher(algorithms.AES(enckey), modes.CBC(enciv), backend=default_backend())
e_ = ciph.encryptor()
padd = padding.PKCS7(128).padder()
pb = padd.update(form.encode()) + padd.finalize()
ct_bytes = e_.update(pb) + e_.finalize()
ct = base64.urlsafe_b64encode(ct_bytes).decode()
ck = b64url_esc(b64(rsa_ct))
post = "encrypted=1&ct=%s&ck=%s" % (ct, ck)
print("post len=%d (nohash=1 plain-encrypted variant)" % len(post))

cj = "/tmp/_cj195v"
bsh("rm -f %s" % cj)
bsh("cat > /tmp/_l195v <<'EOF'\n%s\nEOF" % post, t=15)
login = bsh("curl -sk -m 20 -c %s -b %s -H 'Content-Type:application/x-www-form-urlencoded' "
            "-d @/tmp/_l195v 'https://192.168.8.195/login_web_app.cgi' 2>/dev/null" % (cj, cj), t=30)
print("login resp:", login[:400])
failed = ("failurecount" in login) or ("default password" in login.lower())

if failed:
    print("\n>>> nohash=1 variant also rejected. 195's web password is not the sticker's. STOPPING credential attempts.")
    b.close(); print("STOP-NOLOGIN"); sys.exit(0)

print("\n>>> LOGIN OK (nohash=1). Firing 195-side onboarding:")
mode = bsh("curl -sk -m 15 -b %s 'https://192.168.8.195/whw_beacon_mode_app_status_web_app.cgi?getWorkMode' 2>/dev/null" % cj, t=25)
print("workmode:", mode[:300])
mesh = bsh("curl -sk -m 15 -b %s 'https://192.168.8.195/mesh_status_web_app.cgi' 2>/dev/null" % cj, t=25)
print("mesh_status:", mesh[:300])
pbc = bsh("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
print("pbc fired:", pbc[:300])

print("\n== [C] BERYL: onboarding window + watch 120s ==")
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge",{"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login",{"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])).get("result")
try: print("trigger_onbd_scan ->", brpc("trigger_onbd_scan",{}))
except Exception as e: print("trigger exc:", str(e)[:80])
print("onbd_code:", json.dumps(brpc("get_onbd_code",{})))
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
seen = 0
for i in range(24):
    time.sleep(5)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f'" % mk_i, t=10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|scan (started|finished)|topolog|join'" % mk_m, t=10)
    if rx:
        seen += 1
        print("[%2ds] i1905d RX(195) NEW: %s" % (5*(i+1), rx[-400:]))
    if gl: print("[%2ds] gl-mesh: %s" % (5*(i+1), gl[-400:]))
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=10) or mk_i)
    mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null", t=10) or mk_m)
w = brpc("get_wps_status",{})
print("wpslist:", json.dumps(w)[:400])
print("PBC-FROM-195 watch done; genuine beacon frames seen: %d" % seen)
b.close()
print("DONE")


