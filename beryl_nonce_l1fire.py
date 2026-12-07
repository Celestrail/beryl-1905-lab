"""Poll 193 back as root @ 28.1 -> probe login nonce -> if alive: L1 RSA login + fire the
403-gated zerotouch writers (AddBeacon + onb start/poll), capture all under [CODE].
Then re-apply Beryl cheat (new_join_confirmed=1) + restart gl-mesh/i1905d so SEARCH resumes."""
import os, sys, time, json, hashlib, socket
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from beryl_ssh import BerylSSH
import gl_router as G
import requests, urllib3, base64, urllib.parse
urllib3.disable_warnings()
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

def code(m): print("[CODE] " + m)
def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(1.5); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False

# 1) wait for 193 root @ 28.1 (up to ~4 min)
print("=== waiting for 193 @ 28.1 (re-promoted root) ===")
ip193 = None
end = time.time() + 240
while time.time() < end:
    if t("192.168.28.1", 443):
        n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
        if n.login():
            ms = n.get("mesh_status_web_app.cgi")
            wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
            sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
            if "ALCLB2B28282" in sn:
                ip193 = "192.168.28.1"
                print("193 @ 28.1: workMode=%s is_rgwSerialNo=%s" % (wm, sn))
                break
        time.sleep(10)
if not ip193:
    print("193 root not up at 28.1 within window - stopping (re-run later)")
    sys.exit(0)

# 2) THE LOGIN-MOUNCE ANSWER: does nonce respond now that 193 is root again?
print("\n=== login nonce probe (root mode) ===")
H = ip193
s = requests.Session(); s.verify = False
s.headers.update({"Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})
nonce_ok = False
try:
    ch = s.post("https://%s/login_app.cgi?nonce" % H, data="userName=admin", timeout=15).json()
    print("nonce: ALIVE alg=%s salt=%s" % (ch.get("alg"), str(ch.get("salt"))[:10]))
    nonce_ok = True
except Exception as e:
    print("nonce: still EMPTY/dead ->", str(e)[:80])

if nonce_ok:
    # full L1 RSA app login (the archive shape)
    pw = "__NOKIA_UI_PASS__"
    pw_hash = sha256_crypt(pw, ch["salt"])
    aes_key = os.urandom(16); aes_iv = os.urandom(16)
    k64 = base64.b64encode(aes_key).decode(); v64 = base64.b64encode(aes_iv).decode()
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(pw_hash, safe=""), _url_b64(ch["nonce"]), _url_b64(k64), _url_b64(v64)))
    ct = aes_cbc_encrypt(aes_key, aes_iv, payload.encode())
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
    body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()), _url_b64(base64.b64encode(ck).decode()))
    code("POST /login_app.cgi | encrypted=1&ct=<AES-CBC L1 creds RSA-wrapped>  (L1 app login)")
    r = s.post("https://%s/login_app.cgi" % H, data=body, timeout=20)
    try:
        d = r.json()
    except Exception:
        d = {"raw": r.text[:200]}
    print("login_app -> %d %s" % (r.status_code, json.dumps(d)[:200]))
    tok = d.get("token") or d.get("csrf_token") or ""
    if d.get("sid"):
        s.cookies.set("sid", d["sid"])
        print("L1 sid minted -> privileged writers now carry the app session")

    # 3) fire the 403-gated zerotouch writers with the L1 session
    BERYL = "a2831544f5fdb6ed"
    for body2, label in [
        ("act=AddBeacon&BeaconSrn=%s&csrf_token=%s" % (BERYL, tok), "AddBeacon Beryl(no-ALCL)"),
        ("act=AddBeacon&BeaconSrn=%s" % BERYL, "AddBeacon Beryl (no csrf)"),
    ]:
        code("POST /whw_zerotouchonb_app.cgi | %s" % label)
        try:
            rr = s.post("https://%s/whw_zerotouchonb_app.cgi" % H, data=body2, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:160]))
        except Exception as e:
            print("   err:", str(e)[:80])
    for gm in ("start", "poll", "poll", "poll"):
        code("GET /whw_zerotouchonb_status_app.cgi?gmode=%s" % gm)
        try:
            rr = s.get("https://%s/whw_zerotouchonb_status_app.cgi?gmode=%s" % (H, gm), timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:160]))
        except Exception as e:
            print("   err:", str(e)[:80])
        time.sleep(4)

# 4) Beryl: re-apply cheat + revive daemons
print("\n=== Beryl: re-apply cheat + revive i1905d ===")
b = BerylSSH()
rc, out, _ = b.run(
    "uci set gl-mesh.@base[0].new_join_confirmed=1 && uci set gl-mesh.@base[0].onboard=1 && "
    "uci commit gl-mesh && echo cheat-set; "
    "/etc/init.d/gl-mesh restart 2>&1 | head -3; sleep 12; "
    "echo '== daemons =='; pgrep -a i1905d; pgrep -a gl-mesh; pgrep -a wld; "
    "echo '== i1905d SEARCH resumed? =='; sleep 5; grep -a 'AP_AUTOCONFIG' /var/log/i1905d.log 2>/dev/null | tail -3; "
    "echo '== uci now =='; uci show gl-mesh 2>/dev/null | grep -E 'new_join|onboard='",
    timeout=90)
print(out)

# 5) final poll: adoption?
try:
    ch2 = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch2["salt"])
    sid2 = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch2["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid2, m, p or {}]); return r.get("result", r.get("error"))
    for i in range(5):
        st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else s
        topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
        fam = [c for c in cl if (c.get("mac") or "").lower() in ("MAC_17", "MAC_24")]
        print("[%s] scan=%s add=%s fam=%s" % (time.strftime("%H:%M:%S"), s.get("onbd_scan_status") if s else "?",
              s.get("node_add_status") if s else "?", [c.get("mac") + ":t" + str(c.get("type")) for c in fam] or "-"))
        time.sleep(30)
except Exception as e:
    print("poll err:", str(e)[:100])
b.close()
print("DONE")


