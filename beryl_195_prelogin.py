"""195 PRELOGIN/work-mode read (open CGIs) + PLAIN-form login (admin/__PSK_CANDIDATE__) + fire PBC + watch Beryl.
All HTTPS from Beryl (L2-reaches 8.195). Uses drive2's proven crypto helpers for the hash chain,
but sends the PLAIN (non-encrypted) login body this time.
"""
import os, sys, json, time, hashlib, base64, secrets
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

USER = "admin"
PASS = os.environ.get("N195PASS", "__PSK_CANDIDATE__")   # sticker-confirmed default

b = BerylSSH()
def bsh(cmd, t=30):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

def curl195(path, post=None, cookie=None, extra=""):
    c = ("curl -sk -m 20 -b %s " % cookie) if cookie else "curl -sk -m 20 "
    body = (" -H 'Content-Type:application/x-www-form-urlencoded' -d @%s " % cookie) if post else ""
    return bsh(c + body + "'https://192.168.8.195%s' 2>/dev/null" % path, t=30)

print("== [A] 195 open status CGIs (pre-login) ==")
for p in ("/prelogin_status_web_app.cgi",
          "/main_web_app.cgi",
          "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode",
          "/capabilities_status_web_app.cgi",
          "/mesh_status_web_app.cgi"):
    print("  %-46s -> %s" % (p, curl195(p)[:200]))

print("\n== [B] 195 login nonce ==")
nz = json.loads(bsh("curl -sk -m 15 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null", t=25))
nonce, rk, salt = nz["nonce"], nz.get("randomKey",""), nz.get("salt","")
print("nonce=%s randomKey=%s salt=%s iterations=%s" % (nonce[:24], rk, salt, nz.get("iterations","?")))

def b64(d): return base64.b64encode(d).decode()
def b64url_esc(s): return s.replace("+","-").replace("/","_").replace("=",".")
def sha256url(a, b_): return b64url_esc(b64(hashlib.sha256(("%s:%s" % (a, b_)).encode()).digest()))

P    = b64(hashlib.sha256(("%s:%s" % (USER, PASS)).encode()).digest())
ue   = sha256url(P, nonce)            # response
se   = sha256url(USER, nonce)         # userhash
ye   = sha256url(rk, nonce)           # RandomKeyhash
nonce_esc = b64url_esc(nonce)
enckey = b64url_esc(b64(secrets.token_bytes(16)))
enciv  = b64url_esc(b64(secrets.token_bytes(16)))

plain = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=0&hPassword="
         % (se, ye, ue, nonce_esc, enckey, enciv))
print("plain form (80):", plain[:80])

cj = "/tmp/_cj195p"
bsh("rm -f %s" % cj)
bsh("cat > /tmp/_l195p <<'EOF'\n%s\nEOF" % plain, t=15)
login = bsh("curl -sk -m 20 -c %s -b %s -H 'Content-Type:application/x-www-form-urlencoded' "
            "-d @/tmp/_l195p 'https://192.168.8.195/login_web_app.cgi' 2>/dev/null" % (cj, cj), t=30)
print("\n== [C] 195 login (PLAIN form, sticker pw) ==")
print("login resp:", login[:400])
ok = ('"result":' in login and '"result":-1' not in login and '"failurecount"' not in login) or ('"result":1' in login) or ('"result":0' in login and 'failure' not in login.lower())

if "failurecount" in login or "default password" in login:
    print(">>> plain-form login REJECTED again (wrong shape OR factory-mode web gate).")
else:
    print(">>> login accepted -> firing WPS-PBC")

print("\n== [D] fire 195 WPS-PBC (device-side onboarding) ==")
pbc = bsh("curl -sk -m 25 -b %s 'https://192.168.8.195/wlan_config_web_app.cgi?pbc' 2>/dev/null" % cj, t=35)
print("pbc:", pbc[:300])

print("\n== [E] BERYL: trigger onboarding window + watch 40s ==")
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
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
for i in range(8):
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
print("PRELOGIN+PLAIN-LOGIN PBC DONE")


