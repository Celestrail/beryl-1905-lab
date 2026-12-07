"""195 FIX v3 (re-cable topology): PC Ethernet4 = 192.168.18.4 gw 18.1 (195 OOB subnet).
[1] probe 18.1 (+sweep 18.2-40) for OOB admin (serial ALCLB2A55934 = 195)
[2] encrypted L1 login (live in OOB)
[3] Beryl onbd_code via gl_router @ 8.1 (reached over Wi-Fi2 br-lan)
[4] zerotouch AddBeacon->Beryl + pairing code + start/poll
[5] watch Beryl GL layer (add nodes) + 195 root_info + prplmesh"""
import os, sys, json, time, base64, urllib.parse, hashlib
sys.path.insert(0, os.getcwd())
import requests, urllib3, concurrent.futures as cf
urllib3.disable_warnings()
from nokia_beacon2 import sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; Build/BP2A.250605.031.A3)"
TARGET = "ALCLB2A55934"

def chk(ip):
    try:
        r = requests.get("https://%s/login_app.cgi?chk" % ip, verify=False, timeout=6,
                         headers={"User-Agent": UA})
        if "gwsnum" in r.text:
            j = r.json()
            return j
    except Exception:
        pass
    return None

print("== [1] locate OOB admin on 18.x ==")
found = None
j = chk("192.168.18.1")
if j and j.get("gwsnum") == TARGET:
    found = "192.168.18.1"
    print("OOB admin at 18.1: serial=%s onboard=%s gwstatus=%s gwready=%s workmode=n/a"
          % (j.get("gwsnum"), j.get("onboard"), j.get("gwstatus"), j.get("gwready")))
elif j:
    print("18.1 is %s (NOT 195) - sweeping..." % j.get("gwsnum"))
if not found:
    def probe(ip):
        jj = chk(ip)
        if jj and jj.get("gwsnum") == TARGET:
            return ip, jj
        return None
    with cf.ThreadPoolExecutor(32) as ex:
        for h in ex.map(probe, ["192.168.18.%d" % i for i in range(2, 41)]):
            if h:
                found, j = h
                print("OOB admin found at", found)
                break
if not found:
    print("!! 195 OOB admin not on 18.x - stopping (report for next step)")
    sys.exit(0)

BASE = "https://" + found
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})

print("\n== [2] encrypted L1 login @ %s ==" % found)
chj = None
for _ in range(3):
    try:
        chj = s.post(BASE + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
        if chj.get("salt") and chj.get("pubkey"):
            break
    except Exception:
        time.sleep(2)
if not chj:
    print("!! ?nonce still empty - OOB L1 not active. Stopping.")
    sys.exit(0)
ph = sha256_crypt(PW, chj["salt"])
k = os.urandom(16); v = os.urandom(16)
k64 = base64.b64encode(k).decode(); v64 = base64.b64encode(v).decode()
payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
           % (chj["randomKey"], urllib.parse.quote(ph, safe=""), _url_b64(chj["nonce"]),
              _url_b64(k64), _url_b64(v64)))
ct = aes_cbc_encrypt(k, v, payload.encode())
pub = serialization.load_pem_public_key(chj["pubkey"].encode())
ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                    _url_b64(base64.b64encode(ck).decode()))
r = s.post(BASE + "/login_app.cgi", data=body, timeout=15)
try:
    d = r.json()
except Exception:
    d = {"raw": r.text[:200]}
print("L1 login:", json.dumps(d)[:240])
if "sid" not in d:
    print("!! no sid - stopping")
    sys.exit(0)
s.cookies.set("sid", d["sid"])

def post(cgi, data2, label):
    print("  POST /%s (%s)" % (cgi, label))
    try:
        r = s.post(BASE + "/" + cgi, data=data2, timeout=15)
        print("    -> %d %s" % (r.status_code, r.text.split("\r\n\r\n", 1)[-1][:200]))
        return r
    except Exception as e:
        print("    ERR", str(e)[:90]); return None

print("\n== [3] Beryl onbd_code (via 8.1 over Wi-Fi2) ==")
code = None
try:
    import gl_router as G
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    chh = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
    st = G.rpc("call", [sid, "mesh", "status", {}]).get("result") or {}
    code = (st.get("onbd_code") or {}).get("code")
    print("Beryl onbd_code:", code, "remain=", (st.get("onbd_code") or {}).get("remain"),
          "| node_add=", st.get("node_add_status"), "| onbd_scan=", st.get("onbd_scan_status"))
except Exception as e:
    print("gl_router ERR (Beryl down via 8.1?):", str(e)[:90])

print("\n== [4] fire 195 join to Beryl ==")
r = s.get(BASE + "/whw_zerotouchonb_status_app.cgi", timeout=15)
print("zt status:", r.status_code, r.text.split("\r\n\r\n", 1)[-1][:180])
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN, "AddBeacon->Beryl")
time.sleep(2)
if code:
    post("whw_zerotouchonb_app.cgi", "act=JoinRoot&code=%s" % code, "pairing code")
r = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=15)
print("zt start:", r.status_code, r.text.split("\r\n\r\n", 1)[-1][:180])

print("\n== [5] watch Beryl GL-layer (3 min) ==")
from beryl_ssh import BerylSSH
bb = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = bb.run(cmd, timeout=t); return (out or "").strip()
    except Exception:
        return ""
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
done = False
for i in range(18):
    time.sleep(10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|PRECONFIG-CANDIDATE|e0:1f:2b' | tail -3" % mk_g, t=14)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE 'RX src: e0:1f:2b' | tail -2" % mk_i, t=14)
    ag = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=16)
    try: agn = json.loads(ag).get("Controller", {}).get("Agents connected")
    except Exception: agn = "?"
    line = "[%2ds] agents=%s" % (10 * (i + 1), agn)
    if gl: line += " | gl: " + gl.replace("\n", " ")[:170]
    if rx: line += " | RX195: " + rx.replace("\n", " ")[:130]
    print(line)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    if "add nodes success" in gl:
        done = True
        break
    try:
        rp = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=10)
        ptxt = rp.text.split("\r\n\r\n", 1)[-1][:150]
        if any(x in ptxt for x in ("success", "completed", "done", "joined")):
            print("   zt poll: %s" % ptxt)
    except Exception:
        pass
print("\n-- GL topology now --")
try:
    import gl_router as G
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    chh = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
    topo = G.rpc("call", [sid, "mesh", "get_topology", {}]).get("result")
    nodes = topo if isinstance(topo, list) else (topo or {}).get("nodes", [])
    print(json.dumps(nodes)[:600] if nodes else "(GL topology still empty)")
except Exception as e:
    print("topology ERR", str(e)[:90])
try:
    r = s.get(BASE + "/mesh_status_web_app.cgi", timeout=12)
    ms = json.loads(r.text.split("\r\n\r\n", 1)[-1])
    print("195 root_info:", json.dumps(ms.get("root_info"))[:260])
    print("195 workMode:", s.get(BASE + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12).text[:120])
except Exception as e:
    print("195 mesh_status ERR", str(e)[:80])
bb.close()
print("\nDONE (GL add-nodes success: %s)" % done)


