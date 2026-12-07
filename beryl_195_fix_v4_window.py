"""195 FIX v4: re-reset 195 and catch the OOB onboarding window early.
Topology (re-cabled): PC Ethernet4=18.4 gw 18.1 (195 OOB LAN, DHCP) | PC WiFi2=8.212 (Beryl br-lan, ICS).
[1] web login 18.1 -> fire restore_web_app.cgi?restore_glb (195 reboots; PC 18.x lease drops)
[2] wait: PC re-DHCPs; find new OOB gateway (may stay 18.1 or move to a new x.1); poll ?chk
    until onboard:1 (up to ~5 min post-boot)
[3] in-window: ?nonce -> encrypted L1 login -> zerotouch AddBeacon->Beryl serial
    (+ Beryl onbd_code if 195 asks) -> gmode=start + polls
[4] watch Beryl (ssh 8.1 + gl_router): i1905d RX e0:1f:2b (now via rax3 WiFi), gl-mesh
    add-node lines, prplmesh Agents, GL topology; 195 root_info from OOB admin
All reversible (factory reset on 195 = the authorized move; no Beryl mutation)."""
import os, sys, json, time, base64, urllib.parse, hashlib, re, subprocess
sys.path.insert(0, os.getcwd())
import requests, urllib3, concurrent.futures as cf
urllib3.disable_warnings()
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"
UA = "Dalvik/2.1.1 (Linux; U; Android 10; SM-G965F)"

def ps(cmd, to=90):
    r = subprocess.run(["powershell","-NoProfile","-Command",cmd],
                       capture_output=True, text=True, timeout=to)
    return (r.stdout + r.stderr).strip()

def pc_eth4_gw():
    """Return (ip, gw) of Ethernet4 from ipconfig."""
    out = ps("ipconfig | Select-String 'IPv4 Address|Default Gateway' | Select-Object -First 20")
    ips = re.findall(r"192\.168\.18\.\d+", out)
    gws = re.findall(r"192\.168\.(\d{1,3})\.1", out)
    return ips[0] if ips else None, ("192.168." + gws[0] + ".1") if gws else None

def probe(ip):
    try:
        r = requests.get("https://%s/login_app.cgi?chk" % ip, verify=False, timeout=6,
                         headers={"User-Agent": UA})
        j = r.json()
        if j.get("gwsnum") == "ALCLB2A55934":
            return j
    except Exception:
        pass
    return None

# ---------- [1] re-reset 195 ----------
print("== [1] fire factory reset on 195 @ 18.1 ==")
w = Beacon2("192.168.18.1", "admin", PW)
if not w.login():
    print("18.1 login FAIL - abort"); sys.exit(0)
r = w.s.post(w.base + "/restore_web_app.cgi?restore_glb",
             data="csrf_token=%s" % w.token, timeout=12, allow_redirects=False)
try:
    print("reset -> %d %s" % (r.status_code, r.text.strip()[:100]))
except Exception as e:
    print("reset -> socket drop (%s) = accepted/rebooting" % str(e)[:70])
print("195 rebooting; PC will lose 18.x lease ~30-60s...")

# ---------- [2] wait for OOB admin back with onboard:1 ----------
print("\n== [2] wait for OOB onboarding window (onboard:1) ==")
in_window = None
deadline = time.time() + 330
while time.time() < deadline:
    time.sleep(15)
    ip, gw = pc_eth4_gw()
    cands = [gw] if gw else []
    cands += ["192.168.18.1"]
    # also sweep the PC's own subnet gateway +- few
    if ip:
        sub = ip.rsplit(".", 1)[0] + "."
        cands += [sub + str(i) for i in (1, 100, 254)]
    for c in dict.fromkeys(c + "" for c in cands if c):
        j = probe(c)
        if j:
            ob = j.get("onboard")
            print("[%s] OOB admin @ %s: onboard=%s gwstatus=%s gwready=%s"
                  % (time.strftime("%H:%M:%S"), c, ob, j.get("gwstatus"), j.get("gwready")))
            if ob in (1, "1", True):
                in_window = c
                print(">>> ONBOARDING WINDOW OPEN - executing L1 join now")
                break
    if in_window:
        break
if not in_window:
    print("!! window missed (onboard stayed 0) - will retry after full boot settles; check manually")
    sys.exit(0)

# ---------- [3] L1 login + zerotouch join to Beryl ----------
print("\n== [3] encrypted L1 login @ %s ==" % in_window)
BASE = "https://" + in_window
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})
ch = None
for _ in range(4):
    try:
        ch = s.post(BASE + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
        if ch.get("salt") and ch.get("pubkey"):
            break
        ch = None
    except Exception:
        time.sleep(2)
if not ch:
    print("!! ?nonce still empty in window - aborting cleanly (state: 195 freshly reset, retry later)")
    sys.exit(0)
ph = sha256_crypt(PW, ch["salt"])
k = os.urandom(16); v = os.urandom(16)
k64 = base64.b64encode(k).decode(); v64 = base64.b64encode(v).decode()
payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
           % (ch["randomKey"], urllib.parse.quote(ph, safe=""), _url_b64(ch["nonce"]),
              _url_b64(k64), _url_b64(v64)))
ct = aes_cbc_encrypt(k, v, payload.encode())
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
pub = serialization.load_pem_public_key(ch["pubkey"].encode())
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
    print("!! no sid - aborting"); sys.exit(0)
s.cookies.set("sid", d["sid"])

def post(cgi, data2, label):
    print("  POST /%s (%s)" % (cgi, label))
    try:
        r = s.post(BASE + "/" + cgi, data=data2, timeout=15)
        print("    -> %d %s" % (r.status_code, r.text.split("\r\n\r\n", 1)[-1][:200]))
        return r
    except Exception as e:
        print("    ERR", str(e)[:90]); return None

# Beryl onbd_code (WiFi2 -> 8.1)
code = None
try:
    import gl_router as G
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    chh = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
    sidb = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
    st = G.rpc("call", [sidb, "mesh", "status", {}]).get("result") or {}
    code = (st.get("onbd_code") or {}).get("code")
    print("Beryl onbd_code:", code, "remain=", (st.get("onbd_code") or {}).get("remain"))
except Exception as e:
    print("onbd_code ERR", str(e)[:90])

print("\n-- fire 195 join to Beryl --")
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN, "AddBeacon->Beryl root")
time.sleep(2)
if code:
    post("whw_zerotouchonb_app.cgi", "act=JoinRoot&code=%s" % code, "pairing code")
r = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=15)
print("zt start:", r.status_code, r.text.split("\r\n\r\n", 1)[-1][:180])

# ---------- [4] watch ----------
print("\n== [4] Beryl watch (4 min) + 195 poll ==")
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
for i in range(24):
    time.sleep(10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|PRECONFIG-CANDIDATE|e0:1f:2b' | tail -3" % mk_g, t=14)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE 'RX src: e0:1f:2b' | tail -2" % mk_i, t=14)
    if i % 3 == 0:
        try:
            rp = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=10)
            print("   zt poll: %s" % rp.text.split("\r\n\r\n", 1)[-1][:140])
        except Exception:
            pass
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
        done = True; break
print("\n-- GL topology --")
try:
    import gl_router as G
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    chh = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
    sidb = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
    topo = G.rpc("call", [sidb, "mesh", "get_topology", {}]).get("result")
    nodes = topo if isinstance(topo, list) else (topo or {}).get("nodes", [])
    print(json.dumps(nodes)[:600] if nodes else "(GL topology still empty)")
except Exception as e:
    print("topology ERR", str(e)[:90])
try:
    r = s.get(BASE + "/mesh_status_web_app.cgi", timeout=12)
    ms = json.loads(r.text.split("\r\n\r\n", 1)[-1])
    print("195 root_info:", json.dumps(ms.get("root_info"))[:280])
    print("195 workMode:", s.get(BASE + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12).text[:120])
except Exception as e:
    print("195 mesh_status ERR", str(e)[:80])
bb.close()
print("\nDONE (GL add-nodes success: %s)" % done)


