"""195 FWA/salt login chain (bundle's isFWADevice branch) -> if success: workmode + PBC + watch Beryl.
FWA chain (from bundle):
 1. nz = GET login_web_app.cgi?nonce  -> nonce, (no iterations, randomKey="")
 2. userhash = sha256url(username, nonce)   # e(b64(sha256(u+":"+nonce)))
 3. POST login_web_app.cgi?salt body: userhash=<uh>&nonce=<b64url(nonce)>  -> data.alati
 4. j = alati + password  (iterations unset -> ue>=1 false -> no iterated SHA)
 5. he = crypto_page.sha256(username, j.lower()) = b64(sha256(u + ":" + j_lower))
 6. response = sha256url(he, nonce) = b64url_esc(he)
 7. POST login_web_app.cgi: userhash&RandomKeyhash=sha256url("",nonce)&response&nonce&enckey&enciv&nohash=0
Two password attempts max: sticker P, then empty. STOP after (lockout discipline).
"""
import os, sys, json, time, hashlib, base64, secrets
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

USER = "admin"

b = BerylSSH()
def c(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception:
        return ""

def b64(d): return base64.b64encode(d).decode()
def b64url_esc(s): return s.replace("+","-").replace("/","_").replace("=",".")
def h_pair(a, bb): return b64(hashlib.sha256(("%s:%s" % (a, bb)).encode()).digest())  # crypto_page.sha256
def sha256url(a, bb): return b64url_esc(h_pair(a, bb))
def sha256url_of_b64(a, bb): return b64url_esc(b64url_esc(h_pair(a, bb)))  # e(h(...)) where h returns b64

cj = "/tmp/_cj195f"
def fwa_login(pw, label):
    bsh_nonce = c("curl -sk -m 15 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null", t=25)
    print("[%s] nonce resp: %s" % (label, bsh_nonce[:200]))
    nz = json.loads(bsh_nonce)
    nonce = nz["nonce"]
    uh = sha256url(USER, nonce)
    c("rm -f %s" % cj, t=10)
    c("cat > /tmp/_s1 <<'EOF'\nuserhash=%s&nonce=%s\nEOF" % (uh, b64url_esc(nonce)), t=10)
    salt_resp = c("curl -sk -m 15 -b %s -H 'Content-Type:application/x-www-form-urlencoded' "
                  "-d @/tmp/_s1 'https://192.168.8.195/login_web_app.cgi?salt' 2>/dev/null" % cj, t=25)
    print("[%s] salt resp: %s" % (label, salt_resp[:200]))
    try:
        alati = json.loads(salt_resp).get("data", {}).get("alati", "")
    except Exception:
        alati = ""
    if not alati:
        print("[%s] no alati -> this device does not use the FWA/salt chain. ABORT." % label)
        return None
    j = (alati + pw).lower()
    he = h_pair(USER, j)                 # b64(sha256("admin:" + j))
    resp = b64url_esc(he)               # e(h())
    rkh = b64url_esc(h_pair("", nonce)) # RandomKeyhash = sha256url("", nonce) (randomKey empty)
    form = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s"
            "&enckey=%s&enciv=%s&nohash=0&hPassword=") % (
        uh, rkh, resp, b64url_esc(nonce),
        b64url_esc(b64(secrets.token_bytes(16))), b64url_esc(b64(secrets.token_bytes(16))))
    c("cat > /tmp/_l195f <<'EOF'\n%s\nEOF" % form, t=10)
    lr = c("curl -sk -m 20 -c %s -b %s -H 'Content-Type:application/x-www-form-urlencoded' "
            "-d @/tmp/_l195f 'https://192.168.8.195/login_web_app.cgi' 2>/dev/null" % (cj, cj), t=30)
    print("[%s] login resp: %s" % (label, lr[:300]))
    return lr

def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")

lr = fwa_login("__PSK_CANDIDATE__", "PW=sticker-P")
authed = bool(lr) and "failurecount" not in lr and "default password" not in lr.lower()
if not authed:
    lr = fwa_login("", "PW=empty")
    authed = bool(lr) and "failurecount" not in lr and "default password" not in lr.lower()

if authed:
    print("\n>>> FWA login OK. 195 session live -> workmode + PBC:")
    wm = c("curl -sk -m 15 -b %s 'https://192.168.8.195/whw_beacon_mode_app_status_web_app.cgi?getWorkMode' 2>/dev/null" % cj, t=25)
    print("workmode:", wm[:300])
    pbc = c("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
    print("pbc:", pbc[:300])
    try: print("beryl trigger_onbd_scan ->", brpc("trigger_onbd_scan", {}))
    except Exception as e: print("trigger exc:", str(e)[:70])
    print("beryl onbd_code:", json.dumps(brpc("get_onbd_code", {})))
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
    w = brpc("get_wps_status", {})
    print("wpslist:", json.dumps(w)[:400])
    print("genuine 195 frames seen: %d" % seen)
else:
    print("\n>>> BOTH FWA-chain attempts rejected. STOPPING 195 credential attempts.")
    print("Remaining genuine trigger: Nokia WiFi app on a phone -> onboarding code (Beryl serves it; current one read below).")
    print("beryl onbd_code:", json.dumps(brpc("get_onbd_code", {})))
b.close()
print("DONE")


