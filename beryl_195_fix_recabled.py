"""195 FIX after re-cabling: PC Ethernet4 now downstream of 195 -> 195's OOB admin
(192.168.1.1) should be directly reachable over cable.
[0] PC Ethernet4 IP/routes (what changed)
[1] reach 195 OOB admin: 192.168.1.1 + gateway guesses, login_app.cgi?chk
[2] Beryl still reachable? (ping 8.1 / ssh) - determines if we can watch GL layer
[3] if OOB admin up: encrypted L1 login (OOB => live) -> zerotouch AddBeacon->Beryl
    + pairing code (Beryl onbd_code) + start/poll
[4] watch Beryl: i1905d WSC/RX, gl-mesh add-nodes, prplmesh, GL topology
[5] 195's own mesh_status root_info"""
import os, sys, json, time, subprocess, base64, urllib.parse, hashlib, re
sys.path.insert(0, os.getcwd())
import requests, urllib3
urllib3.disable_warnings()
from nokia_beacon2 import sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; Build/BP2A.250605.031.A3)"

def ps(cmd, to=60):
    r = subprocess.run(["powershell","-NoProfile","-Command",cmd],
                       capture_output=True, text=True, timeout=to)
    return (r.stdout + r.stderr).strip()

print("== [0] PC Ethernet4 state after re-cable ==")
print(ps("Get-NetIPConfiguration | Select-Object -ExpandProperty IPv4Addresses | "
         "ForEach-Object { $_.IPAddress + ' (gw ' + $_.PrefixOrigin + ')' } | Select-String '192.168'"))
print(ps("ipconfig | Select-String 'IPv4|Default' | Select-Object -First 12"))

def chk(ip, label):
    print("-- %s (%s) --" % (ip, label))
    try:
        r = requests.get("https://%s/login_app.cgi?chk" % ip, verify=False, timeout=6,
                         headers={"User-Agent": UA})
        print("   %d %s" % (r.status_code, r.text[:220]))
        return r
    except Exception as e:
        print("   %s" % str(e)[:80])
        return None

print("\n== [1] reach 195 OOB admin over cable ==")
found = None
for ip, lbl in (("192.168.1.1","Nokia OOB gateway"), ("192.168.8.195","old br-lan root lease"),
                ("192.168.8.199","old fronthaul lease"), ("192.168.0.1","ICS shared-side guess")):
    r = chk(ip, lbl)
    if r is not None and "gwsnum" in r.text and "ALCLB2A55934" in r.text:
        j = json.loads(r.text)
        print(">>> OOB ADMIN FOUND at %s: onboard=%s gwstatus=%s workMode=? (next)"
              % (ip, j.get("onboard"), j.get("gwstatus")))
        found = ip
        break
if not found:
    print("OOB admin not found on guesses. Sweeping 192.168.1.0/24 for it...")
    import concurrent.futures as cf
    hits = []
    def probe(ip):
        try:
            r = requests.get("https://%s/login_app.cgi?chk" % ip, verify=False, timeout=4,
                             headers={"User-Agent": UA})
            if "ALCLB2A55934" in r.text:
                return ip
        except Exception:
            pass
        return None
    with cf.ThreadPoolExecutor(48) as ex:
        for h in ex.map(probe, ["192.168.1.%d" % i for i in range(2, 60)]):
            if h:
                hits.append(h)
    if hits:
        found = hits[0]
        print(">>> OOB admin at", found)
    else:
        print("!! 195 OOB admin not reachable on 1.0/24 - need netsh/ARP detail; stopping")
        sys.exit(0)

# 195 current mode + workmode
s195 = requests.Session(); s195.verify = False
s195.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})
BASE = "https://" + found
print("\n== [2] Beryl reachability ==")
print("ping 8.1:", "alive" if "alive" in ps("ping -n 2 -w 1500 192.168.8.1 | Select-String 'TTL'") else "DEAD")
try:
    from beryl_ssh import BerylSSH
    bb = BerylSSH()
    print("beryl ssh: OK")
except Exception as e:
    bb = None
    print("beryl ssh: %s" % str(e)[:70])

print("\n== [3] encrypted L1 login @ %s (OOB -> live) ==" % found)
chj = None
for _ in range(3):
    try:
        chj = s195.post(BASE + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
        if chj.get("pubkey") or chj.get("salt"):
            break
    except Exception:
        time.sleep(2)
if not (chj and chj.get("salt")):
    print("!! ?nonce still empty on OOB admin - L1 channel NOT active; stopping cleanly")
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
r = s195.post(BASE + "/login_app.cgi", data=body, timeout=15)
try:
    d = r.json()
except Exception:
    d = {"raw": r.text[:200]}
print("L1 login:", json.dumps(d)[:240])
if "sid" not in d:
    print("!! L1 login returned no sid - stopping")
    sys.exit(0)
s195.cookies.set("sid", d["sid"])
print("sid set:", bool(s195.cookies.get("sid")))

def post(cgi, data2, label):
    print("  POST /%s (%s)" % (cgi, label))
    try:
        r = s195.post(BASE + "/" + cgi, data=data2, timeout=15)
        print("    -> %d %s" % (r.status_code, r.text.split("\r\n\r\n",1)[-1][:200]))
        return r
    except Exception as e:
        print("    ERR", str(e)[:90]); return None

print("\n== [4] Beryl onbd_code + fire 195 join to Beryl ==")
code = None
if bb:
    try:
        import gl_router as G
        G.login("root", os.environ.get("GLPW", "__GLPW__"))
        chh = G.rpc("challenge", {"username": "root"})["result"]
        cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
        sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
            ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
        st = G.rpc("call", [sid, "mesh", "status", {}]).get("result") or {}
        code = (st.get("onbd_code") or {}).get("code")
        print("Beryl onbd_code:", code, "remain=", (st.get("onbd_code") or {}).get("remain"))
    except Exception as e:
        print("onbd_code ERR", str(e)[:90])
# zerotouch status (should be un-gated now)
r = s195.get(BASE + "/whw_zerotouchonb_status_app.cgi", timeout=15)
print("zt status:", r.status_code, r.text.split("\r\n\r\n",1)[-1][:180])
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN, "AddBeacon->Beryl")
time.sleep(2)
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN, "AddBeacon->Beryl (retry)")
if code:
    post("whw_zerotouchonb_app.cgi", "act=JoinRoot&code=%s" % code, "pairing code")
r = s195.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=15)
print("zt start:", r.status_code, r.text.split("\r\n\r\n",1)[-1][:180])

print("\n== [5] watch Beryl GL-layer adoption (3 min) ==")
def bsh(cmd, t=30):
    if not bb: return ""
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
    line = "[%2ds] agents=%s" % (10*(i+1), agn)
    if gl: line += " | gl: " + gl.replace("\n"," ")[:170]
    if rx: line += " | i1905RX: " + rx.replace("\n"," ")[:130]
    print(line)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    if "add nodes success" in gl:
        done = True
        break
    # 195 poll status in parallel
    try:
        rp = s195.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=12)
        ptxt = rp.text.split("\r\n\r\n",1)[-1][:160]
        if any(x in ptxt for x in ("success","completed","joined","Connected","done")):
            print("   zt poll: %s" % ptxt)
    except Exception:
        pass
print("\n-- GL topology now --")
if bb:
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
    # 195's own view
    try:
        r = s195.get(BASE + "/mesh_status_web_app.cgi", timeout=12)
        ms = json.loads(r.text.split("\r\n\r\n",1)[-1])
        print("195 root_info:", json.dumps(ms.get("root_info"))[:260])
        print("195 workMode:", s195.get(BASE + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12).text[:120])
    except Exception as e:
        print("195 mesh_status ERR", str(e)[:80])
if bb: bb.close()
print("\nDONE (GL add-nodes success: %s)" % done)


