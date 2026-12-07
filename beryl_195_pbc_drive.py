"""Drive 195's GENUINE join from Beryl (Beryl L2-reaches 192.168.8.195; PC is NAT-cut).
195 admin = GL.iNet 'Nokia skin' (web_whw, v2304.26.12.A15), HTTPS :443.
Login flow (from its Angular bundle):
  GET /login_web_app.cgi?nonce -> {nonce, pubkey, randomKey?}
  POST /login_web_app.cgi body: userhash=<b64url(sha256('user:nonce'))>
        &RandomKeyhash=<b64url(sha256('randomKey:nonce'))>&response=<b64url(sha256('user:pass'))>
        &nonce=<b64url(nonc
e)>&enckey=<b64url(random16)>&enciv=<b64url(random16)>&nohash=0
    (nohash=0 = response is the sha256-derived user hash; server sets session cookie)
Then fire 195's real triggers:
  GET /mesh_status_web_app.cgi          (what mesh mode / is it a joiner?)
  POST /whw_beacon_mode_app_web_app.cgi?setWorkMode  (set EasyMesh/bridge joiner mode if needed)
  GET /wlan_config_web_app.cgi?pbc     (get_wps_connect_pbc -> device-side WPS PBC = genuine onboarding)
All from Beryl's curl (Beryl can reach 8.195). Watch Beryl i1905d/gl-mesh for the join.
"""
import os, sys, json, time, hashlib, base64, secrets, urllib.request
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

USER = os.environ.get("N195USER", "admin")
PASS = os.environ.get("N195PASS", "__PSK_CANDIDATE__")

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

def curl_195(verb, path, cookie, body=None, hdrs=()):
    h = " ".join("-H '%s'" % x for x in hdrs)
    c = "-b '%s'" % cookie if cookie else ""
    data = "-d '%s'" % body.replace("'", "'\\''") if (verb=="POST" and body) else ""
    cm = "curl -sk -m 15 %s %s %s %s 'https://192.168.8.195%s' 2>/dev/null" % (
        "POST" if verb=="POST" else "", h, c, data, path)
    return bsh(cm, t=30)

def cookiejar():
    return "/tmp/_cj195"

print("== [1] 195 nonce ==")
nonceraw = curl_195("GET", "/login_web_app.cgi?nonce", None)
print("nonce resp:", nonceraw[:400])
try:
    nz = json.loads(nonceraw)
except Exception:
    print("cannot parse nonce JSON; raw above - abort"); b.close(); sys.exit(1)
nonce = nz.get("nonce") or nz.get("Nonce") or ""
pk = nz.get("pubkey") or nz.get("pubKey") or nz.get("randomKey") or ""
print("nonce=%s pubkey_present=%s keys=%s" % (nonce[:20] or "(empty)", bool(pk), list(nz.keys())))

def b64url(x):  # e(): + - > ., / _ , = .
    if isinstance(x, str): x = x.encode()
    s = base64.urlsafe_b64encode(x).decode()
    s = s.replace("+","-").replace("/","_")
    return s
def sha256url(u, v):  # h(R,k)=b64(sha256(R+":"+k)); sha256url = b64url(h(...))
    return b64url(hashlib.sha256(("%s:%s" % (u, v)).encode()).digest())

userhash   = sha256url(USER, nonce)
resp       = sha256url(USER, PASS)
rnd        = secrets.token_bytes(16)
enc16      = secrets.token_bytes(16)
# randomKey comes from nonce response when present; else reuse enckey random (server only hashes it with nonce)
rk = nz.get("randomKey") or base64.b64encode(rnd).decode()
rkh      = sha256url(rk, nonce)
body = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s"
        "&enckey=%s&enciv=%s&nohash=0&hPassword=") % (userhash, rkh, resp, b64url(nonce.encode()),
        b64url(rnd), b64url(enc16))

print("== [2] 195 login POST ==")
cj = cookiejar()
bsh("rm -f %s" % cj)
r = curl_195("POST", "/login_web_app.cgi", None, body, hdrs=("Content-Type:application/x-www-form-urlencoded",))
bsh("true")  # ensure channel alive
print("login resp:", (r or "")[:500])
# grab cookie set by login (curl -c)
print("== [3] 195 mesh status (with fresh login cookies via single curl -c -b run) ==")
# single curl that does login THEN status (server cookie persisted via -c/-b)
combo = ("curl -sk -m 20 -c %s -b %s "
         "-H 'Content-Type:application/x-www-form-urlencoded' "
         "-d '%s' 'https://192.168.8.195/login_web_app.cgi' >/dev/null 2>&1; "
         "curl -sk -m 20 -b %s 'https://192.168.8.195/mesh_status_web_app.cgi' 2>/dev/null") % (cj, cj, body, cj)
mst = bsh(combo, t=60)
print("mesh_status:", mst[:600])

# baseline markers on Beryl
mk = int(bsh("wc -l < /var/log/i1905d.log") or 0)
gm = int(bsh("wc -l < /var/log/gl-mesh") or 0)

print("== [4] BERYL: open onboarding window ==")
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])).get("result")
try:
    print("trigger_onbd_scan ->", brpc("trigger_onbd_scan", {}))
except Exception as e:
    print("trigger exc:", str(e)[:80])
code = brpc("get_onbd_code", {})
print("onbd_code:", json.dumps(code))

print("== [5] FIRE 195 WPS-PBC (genuine, via its admin UI) ==")
pbc = bsh("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
print("pbc resp:", (pbc or "")[:400])
# also try AP-PIN join surface for the record (read-only query of available pins)
apin = bsh("curl -sk -m 15 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?ap_pin' 2>/dev/null" % cj, t=25)
print("ap_pin resp:", (apin or "")[:200])

print("== [6] watch Beryl 40s for the genuine join ==")
for i in range(8):
    time.sleep(5)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f'" % mk)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|join|scan'" % gm)
    if rx or gl:
        print("[%ds] i1905d RX:" % (5*(i+1)), rx[:500])
        print("[%ds] gl-mesh:" % (5*(i+1)), gl[:500])
w = brpc("get_wps_status", {})
print("wpslist:", json.dumps(w)[:400])
print("PBC-DRIVE DONE")
b.close()


