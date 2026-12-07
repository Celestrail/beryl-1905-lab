"""Single bounded login attempt on 195 with password = WiFi key (__WIFI_KEY_195__), then fire PBC + watch Beryl.
Plain hashFlag==1 form (no RSA encryption): userhash=sha256url(username,nonce),
RandomKeyhash=sha256url(randomKey,nonce), response=sha256url(sha256(user:pass),nonce), nohash=0.
"""
import os, sys, json, time, hashlib, base64, secrets
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

USER = "admin"
PASS = os.environ.get("N195PASS", "__WIFI_KEY_195__")   # WiFi key from the sticker

b = BerylSSH()
def bsh(cmd, t=30):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

nz = json.loads(bsh("curl -sk -m 15 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null", t=25))
nonce, rk = nz["nonce"], nz.get("randomKey","")
print("nonce=%s randomKey=%s" % (nonce[:20], rk))

def b64(d): return base64.b64encode(d).decode()
def b64url_esc(s): return s.replace("+","-").replace("/","_").replace("=",".")
def sha256url(a, b_): return b64url_esc(b64(hashlib.sha256(("%s:%s" % (a, b_)).encode()).digest()))

P    = b64(hashlib.sha256(("%s:%s" % (USER, PASS)).encode()).digest())
ue   = sha256url(P, nonce)
se   = sha256url(USER, nonce)
ye   = sha256url(rk, nonce)
nonce_esc = b64url_esc(nonce)
form = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s"
        "&enckey=%s&enciv=%s&nohash=0&hPassword=") % (
        se, ye, ue, nonce_esc, b64url_esc(b64(secrets.token_bytes(16))), b64url_esc(b64(secrets.token_bytes(16))))

cj = "/tmp/_cj195k"
bsh("rm -f %s" % cj)
bsh("cat > /tmp/_l195k <<'EOF'\n%s\nEOF" % form, t=15)
login = bsh("curl -sk -m 20 -c %s -b %s -H 'Content-Type:application/x-www-form-urlencoded' "
            "-d @/tmp/_l195k 'https://192.168.8.195/login_web_app.cgi' 2>/dev/null" % (cj, cj), t=30)
print("login resp:", login[:400])
failed = ("failurecount" in login) or ("result\":-1" in login.replace(" ","")) or ("default password" in login.lower())

if failed:
    print("\n>>> STILL rejected. 195 web password is unknown/locked; stopping credential attempts.")
    b.close()
    print("DONE-FAIL")
    sys.exit(0)

print("\n>>> LOGIN OK -> firing 195 WPS-PBC + reading mode")
mode = bsh("curl -sk -m 15 -b %s 'https://192.168.8.195/whw_beacon_mode_app_status_web_app.cgi?getWorkMode' 2>/dev/null" % cj, t=25)
print("workmode:", mode[:300])
mesh = bsh("curl -sk -m 15 -b %s 'https://192.168.8.195/mesh_status_web_app.cgi' 2>/dev/null" % cj, t=25)
print("mesh_status:", mesh[:300])
pbc = bsh("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
print("pbc:", pbc[:300])

print("\n== BERYL: onboarding window + watch 45s ==")
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge",{"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login",{"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])).get("result")
try: print("trigger_onbd_scan ->", brpc("trigger_onbd_scan",{}))
except Exception as e: print("trigger exc:", str(e)[:80])
code = brpc("get_onbd_code",{}); print("onbd_code:", json.dumps(code))
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
for i in range(9):
    time.sleep(5)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f'" % mk_i, t=10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|scan (started|finished)|topolog|join'" % mk_m, t=10)
    if rx: print("[%2ds] i1905d RX(195): %s" % (5*(i+1), rx[:300]))
    if gl: print("[%2ds] gl-mesh: %s" % (5*(i+1), gl[:300]))
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=10) or mk_i)
    mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null", t=10) or mk_m)
w = brpc("get_wps_status",{})
print("wpslist:", json.dumps(w)[:400])
b.close()
print("KY-LOGIN PBC DONE")


