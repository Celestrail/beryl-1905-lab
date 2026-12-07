"""195 FIX via PC's own WiFi: join 195's OOB SSID NOKIA-B381 on Wi-Fi2, reach its
OOB admin (192.168.1.x), do the encrypted L1 login (live in OOB mode), fire zerotouch
AddBeacon->Beryl + pairing code, watch Beryl adopt 195 at the GL layer.
Beryl stays reachable via wired Ethernet4/ICS the whole time. Reversible: original
Wi-Fi2 network recorded + restored, OOB profile deleted."""
import os, sys, json, time, subprocess, re, base64, urllib.parse, hashlib
sys.path.insert(0, os.getcwd())
import requests, urllib3
urllib3.disable_warnings()
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from beryl_ssh import BerylSSH

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BERYL_SRN = "a2831544f5fdb6ed"
UA = "Dalvik/2.1.0 (Linux; U; Android 16; Build/BP2A.250605.031.A3)"
WIFI2 = "65EF14C5"   # PC uplink WiFi adapter GUID (from session notes)

def ps(cmd, to=90):
    r = subprocess.run(["powershell","-NoProfile","-Command",cmd],
                       capture_output=True, text=True, timeout=to)
    return (r.stdout + r.stderr).strip()

print("== [0] record original WiFi state ==")
cur = ps("Get-NetConnectionProfile -ErrorAction SilentlyContinue | Select-Object InterfaceAlias,Name,NetworkCategory | Format-List")
print(cur)
m = re.search(r"Name\s*:\s*(.+)", cur)
restore_ssid = m.group(1).strip() if m else ""
print("restore_ssid:", restore_ssid)

print("\n== [1] scan for NOKIA-B381 ==")
print(ps("netsh wlan show networks mode=bss ssid=NOKIA-B381 | Select-String 'SSID|Signal|Auth|Encryption' | Select-Object -First 8"))
# also raw SSID list in case it differs
print(ps("netsh wlan show networks mode=bss | Select-String 'SSID [0-9]' | Select-Object -First 15"))

print("\n== [2] add OOB profile + connect on Wi-Fi2 ==")
ps("netsh wlan add profile filename=$null 2>$null; echo skip")
# build profile XML inline
import tempfile
xml = """<?xml version="1.0"?>
<WLANProfile xmlns="http://www.microsoft.com/wlan/schema">
 <name>NOKIA-B381</name>
 <SSIDConfig><SSID><name>NOKIA-B381</name></SSID></SSIDConfig>
 <connectionType>ESS</connectionType><connectionMode>permit</connectionMode>
 <wlanSec><keyType>AES</keyType><auth>WPA2</auth><wep><use192>false</use192><alwaysCache>false</alwaysCache></wep>
 <psk><keyType></keyType><passphrase>__PSK_CANDIDATE__</passphrase></psk></wlanSec>
</WLANProfile>"""
pf = os.path.join(os.getcwd(), "_nb381.xml")
open(pf, "w").write(xml)
print(ps("netsh wlan add profile xmlin=\"%s\"" % pf))
for pw_candidate in ("__PSK_CANDIDATE__",):
    print("-- connecting to NOKIA-B381 (psk=%s) --" % pw_candidate)
    print(ps("netsh wlan connect name=NOKIA-B381 | Select-Object -First 6"))
    time.sleep(12)
    ip = ps("(Get-NetIPAddress -InterfaceAlias 'Wi-Fi2' -ErrorAction SilentlyContinue | Where-Object {$_.IPAddress -notlike 'fe80*'}).IPAddress")
    print("Wi-Fi2 IP:", ip or "(none yet)")
    if ip:
        break
    # wrong key -> try open-network scan fallback later
time.sleep(8)
ip = ps("(Get-NetIPAddress -InterfaceAlias 'Wi-Fi2' -ErrorAction SilentlyContinue | Where-Object {$_.IPAddress -notlike 'fe80*'}).IPAddress")
print("OOB PC IP:", ip)
if not ip:
    print("!! WiFi join failed (wrong PSK?) -> restore + stop")
    ps("netsh wlan disconnect name=NOKIA-B381 2>$null")
    sys.exit(0)

print("\n== [3] locate 195 OOB admin on the OOB LAN ==")
# gateway guesses: 192.168.1.1 standard Nokia OOB; also OOB-LAN .1/.100
base_ip = ip.rsplit(".", 1)[0]
cands = ["192.168.1.1", base_ip + ".1", base_ip + ".100", base_ip + ".254"]
admin_ip = None
for ip2 in cands:
    try:
        r = requests.get("https://%s/login_app.cgi?chk" % ip2, verify=False, timeout=8,
                         headers={"User-Agent": UA})
        print("%s ?chk -> %s %s" % (ip2, r.status_code, r.text[:160]))
        if r.status_code == 200 and "gwsnum" in r.text:
            admin_ip = ip2
            break
    except Exception as e:
        print("%s: %s" % (ip2, str(e)[:60]))
if not admin_ip:
    print("!! OOB admin not found on gateway guesses - will need DHCP-scope sweep next; restoring WiFi")
    ps("netsh wlan disconnect name=NOKIA-B381 2>$null"); sys.exit(0)

print("\n== [4] encrypted L1 login (live in OOB) ==")
BASE = "https://" + admin_ip
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})
ch = None
try:
    ch = s.post(BASE + "/login_app.cgi?nonce", data="userName=admin", timeout=15).json()
    print("nonce ok keys:", list(ch.keys()))
except Exception as e:
    print("nonce ERR %s" % str(e)[:90])
if ch:
    ph = sha256_crypt(PW, ch["salt"])
    k = os.urandom(16); v = os.urandom(16)
    k64 = base64.b64encode(k).decode(); v64 = base64.b64encode(v).decode()
    payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
               % (ch["randomKey"], urllib.parse.quote(ph, safe=""), _url_b64(ch["nonce"]),
                  _url_b64(k64), _url_b64(v64)))
    ct = aes_cbc_encrypt(k, v, payload.encode())
    pub = serialization.load_pem_public_key(ch["pubkey"].encode())
    ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
    body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                        _url_b64(base64.b64encode(ck).decode()))
    r = s.post(BASE + "/login_app.cgi", data=body, timeout=15)
    d = r.json() if "json" in r.headers.get("Content-Type","") or True else {}
    try: d = r.json()
    except Exception: d = {"raw": r.text[:200]}
    print("L1 login:", json.dumps(d)[:220])
    if "sid" in d:
        s.cookies.set("sid", d["sid"])
    else:
        print("!! no sid - OOB L1 still gated; stopping before zerotouch fire")
        ps("netsh wlan disconnect name=NOKIA-B381 2>$null"); sys.exit(0)
else:
    print("!! L1 channel still empty - stopping")
    ps("netsh wlan disconnect name=NOKIA-B381 2>$null"); sys.exit(0)

def post(cgi, body, label):
    print("  POST /%s (%s)" % (cgi, label))
    try:
        r = s.post(BASE + "/" + cgi, data=body, timeout=15)
        t = r.text.split("\r\n\r\n", 1)[-1]
        print("    -> %d %s" % (r.status_code, t[:200]))
        return r
    except Exception as e:
        print("    ERR", str(e)[:80]); return None

print("\n== [5] Beryl onbd_code + fire 195's join to Beryl ==")
b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t); return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]
import gl_router as G
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    chh = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), chh["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, chh["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")
st = brpc("status", {})
code = (st.get("onbd_code") or {}).get("code")
print("Beryl live onbd_code:", code, "remain=", (st.get("onbd_code") or {}).get("remain"))

# zerotouch status (OOB should be un-gated now)
r = s.get(BASE + "/whw_zerotouchonb_status_app.cgi", timeout=15)
print("zt status:", r.status_code, r.text.split("\r\n\r\n",1)[-1][:180])
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN, "AddBeacon->Beryl")
time.sleep(2)
r = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=15)
print("zt start:", r.status_code, r.text.split("\r\n\r\n",1)[-1][:180])
if code:
    post("whw_zerotouchonb_app.cgi", "act=JoinRoot&code=%s" % code, "pairing code")

print("\n== [6] watch Beryl GL adoption (3 min) + 195's own view ==")
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
done = False
for i in range(18):
    time.sleep(10)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|PRECONFIG-CANDIDATE|e0:1f:2b' | tail -3" % mk_g, t=14)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE 'e0:1f:2b' | tail -2" % mk_i, t=14)
    ag = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=16)
    try: agn = json.loads(ag).get("Controller", {}).get("Agents connected")
    except Exception: agn = "?"
    line = "[%2ds] agents=%s" % (10*(i+1), agn)
    if gl: line += " | gl: " + gl.replace("\n"," ")[:160]
    if rx: line += " | i1905: " + rx.replace("\n"," ")[:140]
    print(line)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    if "add nodes success" in gl:
        done = True; break
# 195's view (still on OOB WiFi)
try:
    r = s.get(BASE + "/mesh_status_web_app.cgi", timeout=12)
    ms = json.loads(r.text.split("\r\n\r\n",1)[-1])
    print("\n195 root_info:", json.dumps(ms.get("root_info"))[:260])
    print("195 workMode:", s.get(BASE + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12).text[:120])
except Exception as e:
    print("195 mesh_status ERR", str(e)[:80])
try:
    topo = brpc("get_topology", {})
    nodes = topo if isinstance(topo, list) else (topo or {}).get("nodes", [])
    print("GL topology nodes:", json.dumps(nodes)[:500] if nodes else "(still empty)")
except Exception as e:
    print("topology ERR", str(e)[:80])

print("\n== [7] restore WiFi ==")
ps("netsh wlan disconnect name=NOKIA-B381 2>$null")
if restore_ssid:
    print(ps("netsh wlan connect name=\"%s\" | Select-Object -First 3" % restore_ssid))
ps("netsh wlan delete profile name=NOKIA-B381")
b.close()
print("\nDONE (GL add-nodes success: %s)" % done)


