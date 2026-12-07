"""PATH A EXECUTION (decisive): encrypted L1 login on 195 -> un-gate the zerotouch /
onboarding channel -> trigger 195's own i1905.1 agent to JOIN Beryl -> watch Beryl's
UNGATED open beerocks controller adopt it.
Ports the 193 encrypted-L1 recipe (beryl_193_applogin.py) onto 195 (192.168.8.195).
Reversible + no PC spoofing + no reflash. Stops cleanly if the L1 channel won't un-gate."""
import os, sys, json, time, base64, re, urllib.parse
import requests, urllib3
urllib3.disable_warnings()
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from beryl_ssh import BerylSSH

H195 = "192.168.8.195"
BASE = "https://" + H195
UA = "Dalvik/2.1.0 (Linux; U; Android 16; Build/BP2A.250605.031.A3)"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")   # 195 sticker password

def weblogin():
    n = Beacon2(H195, "admin", PW)
    try:
        if n.login():
            return n
    except Exception:
        pass
    return None

print("== [0] 195 web login (baseline) ==")
w = weblogin()
print("web login:", "OK" if w else "FAIL")

print("\n== [1] encrypted L1 login (nonce + AES + RSA) -> whw_l1_session ==")
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded",
                  "Accept-Charset": "UTF-8"})
def l1_nonce(cgi):
    for _ in range(3):
        try:
            ch = s.post(BASE + "/" + cgi + "?nonce", data="userName=admin", timeout=15).json()
            if ch.get("pubkey") or ch.get("salt"):
                return cgi, ch
        except Exception as e:
            time.sleep(2)
    return None, None

l1cgi, ch = None, None
for cgi in ("login_app.cgi", "l1_login_app.cgi", "app_login_app.cgi"):
    c, j = l1_nonce(cgi)
    if j:
        l1cgi, ch = c, j
        print("L1 nonce via", cgi, "alg=%s keys=%s" % (j.get("alg"), list(j.keys())))
        break
if not ch:
    print("NO encrypted-L1 ?nonce endpoint on 195 -> zerotouch stays 403-gated.")
    print("=> PATH A blocked at the L1 channel; firmware fallback is the next step.")
    sys.exit(0)

pw_hash = sha256_crypt(PW, ch["salt"])
aes_key = os.urandom(16); aes_iv = os.urandom(16)
k64 = base64.b64encode(aes_key).decode(); v64 = base64.b64encode(aes_iv).decode()
payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
           % (ch["randomKey"], urllib.parse.quote(pw_hash, safe=""), _url_b64(ch["nonce"]),
              _url_b64(k64), _url_b64(v64)))
ct = aes_cbc_encrypt(aes_key, aes_iv, payload.encode())
try:
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
except Exception:
    pub = serialization.load_der_public_key(ch["pubkey"].encode()) if isinstance(ch["pubkey"], bytes) else None
if pub is None:
    # 193 used PEM; try wrapping
    try:
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
        pub = None
    except Exception:
        pass
ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15()) if pub else None
body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                    _url_b64(base64.b64encode(ck).decode()) if ck else "")
r = s.post(BASE + "/" + l1cgi, data=body, timeout=15)
try:
    d = r.json()
except Exception:
    d = {"raw": r.text[:200]}
sid = d.get("sid"); tok = d.get("token", "")
print("L1 login:", json.dumps(d)[:200])
l1_ok = bool(sid)
if l1_ok:
    s.cookies.set("sid", sid)
    print("  -> sid OK; whw_l1_session:", bool(s.cookies.get("whw_l1_session") or "whw_l1_session" in r.headers.get("Set-Cookie","")))

print("\n== [2] un-gated zerotouch + onboarding enumeration ==")
def post(cgi, body, label):
    print("  POST /%s | %s" % (cgi, label))
    try:
        rr = s.post(BASE + "/" + cgi, data=body, timeout=15)
        t = rr.text.split("\r\n\r\n", 1)[-1]
        print("     -> %d %s" % (rr.status_code, t[:160]))
        return rr
    except Exception as e:
        print("     ERR", str(e)[:80]); return None
def getq(cgi, qs, label):
    print("  GET  /%s%s | %s" % (cgi, qs, label))
    try:
        rr = s.get(BASE + "/" + cgi + qs, timeout=15)
        t = rr.text.split("\r\n\r\n", 1)[-1]
        print("     -> %d %s" % (rr.status_code, t[:200]))
        return rr
    except Exception as e:
        print("     ERR", str(e)[:80]); return None

# now that the L1 session is up, re-probe the previously-403 writers
zt_status = getq("whw_zerotouchonb_status_app.cgi", "", "zerotouch status (was 403)")
zm = getq("whw_beacon_mode_app.cgi", "?getWorkMode", "workMode (L1 session)")
# the joiner trigger: make 195 (as a root that's re-onboarding) start a zerotouch scan
# toward Beryl's serial. Direction for '195 joins Beryl': Beryl is the root; 195 is the
# beacon. From 195's side, the action is 're-onboard / join' -> act=JoinBeacon or the
# factory-search. Enumerate both spellings; the one that 200s + advances is the trigger.
for act, lbl in (("act=AddBeacon&BeaconSrn=a2831544f5fdb6ed", "AddBeacon -> Beryl serial"),
                 ("act=JoinMesh", "JoinMesh (195 as joiner)"),
                 ("act=StartOnboarding&gmode=start", "StartOnboarding"),
                 ("act=SearchRoot", "SearchRoot")):
    post("whw_zerotouchonb_app.cgi", act + ("&csrf_token=%s" % tok if tok else ""), lbl)

print("\n== [3] trigger 195 onboarding scan + poll status ==")
getq("whw_zerotouchonb_status_app.cgi", "?gmode=start", "gmode=start")
time.sleep(3)
for i in range(5):
    getq("whw_zerotouchonb_status_app.cgi", "?gmode=poll", "gmode=poll %d" % i)
    time.sleep(5)
# 195 state after
try:
    ms = s.get(BASE + "/mesh_status_web_app.cgi", timeout=15).json()
    print("195 mesh_status:", json.dumps(ms)[:400])
except Exception as e:
    print("195 mesh_status ERR:", str(e)[:80])
try:
    print("195 workMode now:", s.get(BASE + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15).text[:120])
except Exception as e:
    print("workMode ERR", str(e)[:60])

print("\n== [4] Beryl: ungated open controller + i1905d watch (90s) ==")
b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t); return (out or "").strip()
    except Exception: return ""
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
CTR = "MAC_24"
for i in range(12):
    time.sleep(8)
    st = bsh("timeout 15 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=20)
    try:
        ag = json.loads(st).get("Controller", {}).get("Agents connected")
    except Exception:
        ag = "?"
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | tail -2" % (mk_i, CTR), t=12)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'e0:1f:2b|adding agent|add nodes|AgentConnected|onboard' | tail -3" % mk_g, t=12)
    line = "[%2ds] open-agents=%s" % (8*(i+1), ag)
    if rx: line += " | i1905dRX(195): " + rx.replace("\n"," ")[:110]
    if gl: line += " | gl-mesh: " + gl.replace("\n"," ")[:130]
    print(line)
    mk_i = int(bsh("wc -l < /ver/log/i1905d.log 2>/dev/null" if False else "wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    if ag not in ("1", "?", 1):
        print(">>> OPEN CONTROLLER ADOPTED A NEW AGENT (Agents connected=%s)" % ag); break
print("\nDONE")


