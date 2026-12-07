"""Deliver 'root = Beryl' to 195 via the APP-L1 channel (beryl_193_applogin.py recipe):
18.1 OOB: login_app.cgi?nonce encrypted L1 session -> whw_zerotouchonb_app.cgi
  act=AddBeacon&BeaconSrn=<Beryl serial> + status ?gmode=start/get/poll;
  also try onbd_code delivery fields. Beryl side: trigger_onbd_scan + 0x0007/watch,
  crash-guarded. Answer to user: the app-login nonce == Beryl's onbd_code (4-digit, rotating)."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
import base64, urllib.parse
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
HOST = "192.168.18.1"
BERYL_SNR = "a2831544f5fdb6ed"   # Beryl's GL serial
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== Beryl nonce (the app-login code) ==")
print("onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA2 onbd_code | head -3").replace("\n"," ")[:90])

print("\n== [1] 18.1 OOB: app-L1 session ==")
s = Beacon2(HOST, "admin", PW).s  # fresh session, not logged in
ch = s.post("https://%s/login_app.cgi?nonce" % HOST, data="userName=admin", timeout=15, verify=False).json()
print("login_app nonce: alg=%s pub=%s... " % (ch.get("alg"), str(ch.get("pubkey"))[:25]))
pw_hash = sha256_crypt(PW, ch["salt"])
k = os.urandom(16); v = os.urandom(16)
k64 = base64.b64encode(k).decode(); v64 = base64.b64encode(v).decode()
payload = ("userhash=admin&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
           % (ch["randomKey"], urllib.parse.quote(pw_hash, safe=""), _url_b64(ch["nonce"]), _url_b64(k64), _url_b64(v64)))
ct = aes_cbc_encrypt(k, v, payload.encode())
pub = serialization.load_pem_public_key(ch["pubkey"].encode())
ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()), _url_b64(base64.b64encode(ck).decode()))
r = s.post("https://%s/login_app.cgi" % HOST, data=body, timeout=15, verify=False)
try: d = r.json()
except Exception: d = {"raw": r.text[:300]}
print("login_app ->", json.dumps(d)[:160])
if "sid" not in d:
    print(">>> app-L1 login failed (needs QR websoc keypair?) - stopping here; Beryl-side watch still valid below")
    sys.exit(0)
s.cookies.set("sid", d["sid"])
tok = d.get("token", "")
print("app session: sid=%s... token=%s..." % (d["sid"][:10], tok[:10] if tok else "none"))

def post(ep, data, label):
    try:
        rr = s.post("https://%s/%s" % (HOST, ep), data=data, timeout=15, verify=False)
        t = rr.text.split("\r\n\r\n",1)[-1]
        print("%-46s -> %d %s" % (label, rr.status_code, t[:150]))
        return rr.status_code, t
    except Exception as e:
        print("%-46s -> %s" % (label, str(e)[:70])); return 0, ""

# [2] announce root = Beryl
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s&csrf_token=%s" % (BERYL_SNR, tok), "AddBeacon Beryl serial")
post("whw_zerotouchonb_status_app.cgi", "gmode=start&csrf_token=%s" % tok, "zerotouch gmode=start")
st,_ = post("whw_zerotouchonb_status_app.cgi", "gmode=get&csrf_token=%s" % tok, "zerotouch gmode=get")
# [2b] try delivering the Beryl nonce-code fields (in case the Nokia zerotouch wants a code)
code = q("ubus call gl-mesh status 2>/dev/null | grep -a '\"code\"' | grep -aoE '[0-9]{4}' | head -1")
if code:
    print("trying onbd_code=%s delivery fields:" % code)
    post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s&PairingCode=%s&OnbdCode=%s&code=%s&csrf_token=%s" % (BERYL_SNR, code, code, code, tok), "AddBeacon + code fields")

# [3] poll zerotouch + mesh root state
print("\n== [3] poll 195 root/zerotouch (90s) ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -1")
adopted = False
for i in range(9):
    time.sleep(10)
    try:
        ms = json.loads(s.post("https://%s/mesh_status_web_app.cgi" % HOST, data="csrf_token=%s" % tok, timeout=15, verify=False).text.split("\r\n\r\n",1)[-1]) if tok else {}
        print(" +%2ds 195 root_info=%s is_rgw=%s" % (10*(i+1), json.dumps(ms.get("root_info"))[:160], json.dumps(ms.get("is_rgwSerialNo"))[:80]))
    except Exception as e: print(" +%2ds 195 re-read: %s" % (10*(i+1), str(e)[:50]))
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|adding agent|got valid|SUCCESS|on_pairing|adding|adopt' | tail -2" % int(q("wc -l < /var/log/gl-mesh") or 0))
    rx = q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -2 | cut -c1-150")
    st2 = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 160").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh)")
    print("      Beryl: up=%s crash=%d scan=[%s] i1905RX195=%s gl=%s" % (up, ba, st2[:60], (rx[:90] or "-"), (gl[:100] or "-")))
    if ba > ba0 or not up:
        print(" !! crash -> RE-BLOCK"); q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        sys.exit("guard failed")
    if topo: adopted=True; print(" >>> 195 IN TOPOLOGY!"); break
print("adopted=%s" % adopted); print("DONE-APPZT")


