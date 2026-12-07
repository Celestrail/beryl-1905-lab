"""195 @18.1 APP-L1 login (login_app.cgi, XHR header) -> app session -> zerotouch AddBeacon Beryl
+ gmode=start; then Beryl trigger_onbd_scan + 90s crash-guarded adopt watch.
App-login nonce == Beryl's onbd_code (shown at top)."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
import base64, requests, urllib3
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
urllib3.disable_warnings()

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
HOST = "192.168.18.1"
BERYL_SNR = "a2831544f5fdb6ed"
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

code = q("ubus call gl-mesh status 2>/dev/null | grep -a '\"code\"' | grep -aoE '[0-9]{4}' | head -1")
print("Beryl onbd_code (the app-login nonce to deliver):", code or "(none)")

s = requests.Session(); s.verify = False
s.headers.update({"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest", "User-Agent": "Mozilla/5.0"})
r = s.post("https://%s/login_app.cgi?nonce" % HOST, data="userName=admin", timeout=15)
print("login_app challenge ct:", r.headers.get("content-type","")[:30])
ch = None
try: ch = r.json()
except Exception: ch = None
if not ch:
    print("app challenge not JSON - body:", r.text[:150].replace("\n"," ")); sys.exit(0)
print("app challenge keys:", sorted(ch.keys()))
pw_hash = sha256_crypt(PW, ch["salt"])
k=os.urandom(16); v=os.urandom(16); k64=base64.b64encode(k).decode(); v64=base64.b64encode(v).decode()
payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
           % (ch["randomKey"], __import__("urllib.parse",fromlist=["parse"]).quote(pw_hash, safe=""),
              _url_b64(ch["nonce"]), _url_b64(k64), _url_b64(v64)))
ct2 = aes_cbc_encrypt(k, v, payload.encode())
pub = serialization.load_pem_public_key(ch["pubkey"].encode())
ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct2).decode()), _url_b64(base64.b64encode(ck).decode()))
rr = s.post("https://%s/login_app.cgi" % HOST, data=body, timeout=15)
try: d = rr.json()
except Exception: d = {"raw": rr.text[:200]}
print("login_app ->", json.dumps(d)[:150])
if "sid" not in d:
    print("app login no sid - channel needs QR websocket keypair (unavailable); stopping"); sys.exit(0)
s.cookies.set("sid", d["sid"]); tok = d.get("token","")
print("app session OK; firing zerotouch AddBeacon Beryl + gmode=start")
def post(ep, data, label):
    try:
        rr2 = s.post("https://%s/%s" % (HOST, ep), data=data, timeout=15)
        t = rr2.text.split("\r\n\r\n",1)[-1]
        print("%-40s -> %d %s" % (label, rr2.status_code, t[:130]))
    except Exception as e: print("%-40s -> ERR %s" % (label, str(e)[:60]))
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s&csrf_token=%s" % (BERYL_SNR, tok), "AddBeacon Beryl")
post("whw_zerotouchonb_app.cgi", "act=StartOnboard&OnbdCode=%s&PairingCode=%s&csrf_token=%s" % (code, code, tok), "StartOnboard code")
post("whw_zerotouchonb_status_app.cgi", "gmode=start&csrf_token=%s" % tok, "gmode=start")
post("whw_zerotouchonb_status_app.cgi", "gmode=get&csrf_token=%s" % tok, "gmode=get")

print("\n== Beryl adopt watch 90s (crash-guarded) ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -1")
adopted = False
for i in range(9):
    time.sleep(10)
    rx = q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -1 | cut -c1-150")
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 160").replace("\n"," ")
    gl = q("tail -200 /var/log/gl-mesh | grep -aiE 'adding agent|got valid|PRECONFIG|on_pairing|SUCCESS' | tail -2")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh)")
    print(" +%2ds up=%s crash=%d scan=[%s] i195RX=%s" % (10*(i+1), up, ba, st[:55], (rx[:90] or "-")))
    if gl: print("   gl-mesh: " + gl.replace("\n"," | ")[:150])
    if ba > ba0 or not up:
        print(" !! crash -> RE-BLOCK"); q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked"); sys.exit("guard failed")
    if topo: adopted=True; print(" >>> 195 IN TOPOLOGY!"); break
try:
    ms = s.post("https://%s/mesh_status_web_app.cgi" % HOST, data="csrf_token=%s" % tok, timeout=15).text
    print("\n195 root_info:", json.dumps(json.loads(ms.split("\r\n\r\n",1)[-1]).get("root_info"))[:200])
except Exception as e: print("195 re-read:", str(e)[:60])
print("adopted=%s DONE" % adopted)


