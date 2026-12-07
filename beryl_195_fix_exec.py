"""195 FIX (execution): 195 is in OOB mode (beams NOKIA-B381, admin moved off 8.195;
fronthaul 8.199 is the live MAC). Steps:
[A] PC: probe 8.195 / 8.199 -> find the OOB admin IP
[B] encrypted L1 login (OOB => login_app.cgi?nonce is live now) -> un-gate zerotouch
[C] read onbd state; trigger 195's join to Beryl (gmode=start) with Beryl's live onbd_code
    (from ubus gl-mesh status) if 195 asks for a pairing code
[D] watch Beryl: gl-mesh 'adding agent'/'add nodes success', i1905d WSC(0x0009),
    prplmesh agents, GL topology -> 195 ONLINE in the web view"""
import os, sys, json, time, base64, urllib.parse, hashlib
sys.path.insert(0, os.getcwd())
import requests, urllib3
urllib3.disable_warnings()
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from beryl_ssh import BerylSSH
import gl_router as G

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
UA = "Dalvik/2.1.0 (Linux; U; Android 16; Build/BP2A.250605.031.A3)"
BERYL_SRN = "a2831544f5fdb6ed"

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")

print("== [A] locate 195 OOB admin (PC) ==")
admin_ip = None
for ip in ("192.168.8.199", "192.168.8.195"):
    try:
        r = requests.get("https://%s/login_app.cgi?chk" % ip, verify=False, timeout=8,
                         headers={"User-Agent": UA})
        j = r.json()
        print("%s ?chk -> %s" % (ip, json.dumps(j)[:220]))
        admin_ip = ip
        break
    except Exception as e:
        print("%s unreachable (%s)" % (ip, str(e)[:70]))
if not admin_ip:
    print("NO OOB admin on 8.x -> needs NOKIA-B381 phone-join (next step). Stopping cleanly.")
    b.close(); sys.exit(0)

print("\n== [B] encrypted L1 login @ %s (OOB => nonce endpoint live) ==" % admin_ip)
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded",
                  "Accept-Charset": "UTF-8"})
BASE = "https://" + admin_ip
ch = None
try:
    ch = s.post(BASE + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
    print("nonce ok: keys=%s alg=%s" % (list(ch.keys()), ch.get("alg")))
except Exception as e:
    print("nonce ERR %s -> falling back to web login" % str(e)[:80])
l1 = False
if ch:
    pw_hash = sha256_crypt(PW, ch["salt"])
    k = os.urandom(16); v = os.urandom(16)
    k64 = base64.b64encode(k).decode(); v64 = base64.b64encode(v).decode()
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(pw_hash, safe=""), _url_b64(ch["nonce"]),
                  _url_b64(k64), _url_b64(v64)))
    ct = aes_cbc_encrypt(k, v, payload.encode())
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
    body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                        _url_b64(base64.b64encode(ck).decode()))
    r = s.post(BASE + "/login_app.cgi", data=body, timeout=15)
    try:
        d = r.json()
    except Exception:
        d = {"raw": r.text[:200]}
    print("L1 login:", json.dumps(d)[:220])
    l1 = "sid" in d
    if l1:
        s.cookies.set("sid", d["sid"])
if not l1:
    print("-> web login fallback")
    n = Beacon2(admin_ip, "admin", PW)
    n.login()
    s = n.s
    s.headers["User-Agent"] = UA

tok = None
try:
    d = s.get(BASE + "/login_app.cgi?chk", timeout=10)
    print("chk now:", d.text[:200])
except Exception:
    pass

def post(cgi, body, label):
    print("  POST /%s (%s)" % (cgi, label))
    try:
        r = s.post(BASE + "/" + cgi, data=body, timeout=15)
        t = r.text.split("\r\n\r\n", 1)[-1]
        print("    -> %d %s" % (r.status_code, t[:180]))
        return r
    except Exception as e:
        print("    ERR", str(e)[:80]); return None
def getq(cgi, qs, label):
    print("  GET /%s%s (%s)" % (cgi, qs, label))
    try:
        r = s.get(BASE + "/" + cgi + qs, timeout=15)
        t = r.text.split("\r\n\r\n", 1)[-1]
        print("    -> %d %s" % (r.status_code, t[:200]))
        return r
    except Exception as e:
        print("    ERR", str(e)[:80]); return None

print("\n== [C] 195 onboarding state + join trigger ==")
getq("whw_zerotouchonb_status_app.cgi", "?gmode=get", "zt status")
getq("whw_onboarding_status_app.cgi", "", "onb status")
print("\n-- Beryl live onbd_code (the pairing code 195 may ask for) --")
st = brpc("status", {})
code = (st.get("onbd_code") or {}).get("code")
print("Beryl onbd_code =", code, "(remain=%s)" % (st.get("onbd_code") or {}).get("remain"))

# 195 join trigger: claim Beryl as root (Beryl serial), then start + poll
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN, "AddBeacon->Beryl")
time.sleep(2)
getq("whw_zerotouchonb_status_app.cgi", "?gmode=start", "zt start")
if code:
    for act in ("act=JoinRoot&code=%s" % code, "act=Onboarding&paircode=%s" % code):
        post("whw_zerotouchonb_app.cgi", act, act.split("&")[0])
for i in range(6):
    time.sleep(6)
    getq("whw_zerotouchonb_status_app.cgi", "?gmode=poll", "poll%d" % i)

print("\n== [D] watch Beryl adoption (2 min) ==")
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
for i in range(14):
    time.sleep(10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|PRECONFIG-CANDIDATE|e0:1f:2b' | tail -3" % mk_g, t=14)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE 'RX src: e0:1f:2b.*(0x0007|0x0008|0x0009)' | tail -2" % mk_i, t=14)
    ag = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1" , t=16)
    try:
        agn = json.loads(ag).get("Controller", {}).get("Agents connected")
    except Exception:
        agn = "?"
    line = "[%2ds] agents=%s" % (10*(i+1), agn)
    if gl: line += " | gl-mesh: " + gl.replace("\n"," ")[:160]
    if rx: line += " | i1905: " + rx.replace("\n"," ")[:120]
    print(line)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    if "add nodes success" in gl:
        print(">>> GL LAYER COMPLETED: add nodes success"); break

print("\n-- GL topology now (does 195 show as a node?) --")
try:
    topo = brpc("get_topology", {})
    nodes = topo if isinstance(topo, list) else (topo or {}).get("nodes", [])
    print(json.dumps(nodes)[:600] if nodes else "(still empty)")
except Exception as e:
    print("topology ERR", str(e)[:80])
print("-- 195 mesh_status (its view of root) --")
try:
    r = s.get(BASE + "/mesh_status_web_app.cgi", timeout=12)
    ms = json.loads(r.text.split("\r\n\r\n",1)[-1]) if r.text else {}
    print("root_info:", json.dumps(ms.get("root_info"))[:240])
    print("workMode:", s.get(BASE + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12).text[:120])
except Exception as e:
    print("mesh_status ERR", str(e)[:80])
b.close()
print("\nDONE")


