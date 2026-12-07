"""195 @18.1 OOB: PLAIN L1 login (193 recipe) -> ConfigOnBoardFlag -> AddBeacon Beryl -> gmode=start
-> poll; Beryl side: trigger_onbd_scan + 90s crash-guarded adopt watch.
L1 = POST /login_app.cgi name=admin&pswd=PW&srip= (Dalvik UA, Set-Cookie sid)."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import requests, urllib3
urllib3.disable_warnings()

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
HOST = "192.168.18.1"; BASE = "https://" + HOST
BERYL_SNR = "a2831544f5fdb6ed"
UA = "Dalvik/2.1.0 (Android 16)"

def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

code = q("ubus call gl-mesh status 2>/dev/null | grep -a '\"code\"' | grep -aoE '[0-9]{4}' | head -1")
print("Beryl onbd_code (app nonce):", code or "(none)")

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8", "Content-Type": "application/x-www-form-urlencoded"})
s.get(BASE + "/login_app.cgi?chk", timeout=10)
r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
sc = r.headers.get("Set-Cookie", "")
pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
pairs = [p for p in pairs if not p.startswith("err=")]
s.headers["Cookie"] = "; ".join(pairs)
print("L1 login -> %d cookie: %s" % (r.status_code, s.headers.get("Cookie","")[:60]))
if "sid" not in sc and "lsid" not in sc:
    print("L1 login got no session cookie - body:", r.text[:150].replace("\n"," ")); sys.exit(0)

def post(ep, data, label, qs=""):
    try:
        rr = s.post(BASE + "/" + ep + qs, data=data, timeout=10)
        t = rr.text.split("\r\n\r\n",1)[-1]
        print("%-44s -> %d %s" % (label, rr.status_code, t[:140].replace("\n"," ")))
        return t
    except Exception as e:
        print("%-44s -> ERR %s" % (label, str(e)[:60])); return ""

def get(ep, qs, label):
    try:
        rr = s.get(BASE + "/" + ep + qs, timeout=10)
        t = rr.text.split("\r\n\r\n",1)[-1]
        print("%-44s -> %d %s" % (label, rr.status_code, t[:200].replace("\n"," ")))
        return t
    except Exception as e:
        print("%-44s -> ERR %s" % (label, str(e)[:60])); return ""

print("\n== pre-state ==")
ms = get("mesh_status_web_app.cgi", "", "mesh_status")[:0] or s.get(BASE + "/mesh_status_web_app.cgi", timeout=10).text
try:
    j = json.loads(ms.split("\r\n\r\n",1)[-1])
    print("is_rgw:", json.dumps(j.get("is_rgwSerialNo"))[:100], "| root_info:", json.dumps(j.get("root_info"))[:140],
          "| workMode:", j.get("workMode"), "| beacons:", json.dumps(j.get("beacon_detail"))[:200])
except Exception as e:
    print("mesh_status:", ms[:200], "| err:", str(e)[:50])

print("\n== zerotouch: un-finalize -> AddBeacon Beryl -> start ==")
post("whw_onboarding_app.cgi", "act=ConfigOnBoardFlag&onboardNew=0", "ConfigOnBoardFlag=0")
time.sleep(4)
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SNR, "AddBeacon Beryl serial")
if code:
    post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s&PairingCode=%s&OnbdCode=%s" % (BERYL_SNR, code, code),
         "AddBeacon + onbd_code=%s" % code)
time.sleep(3)
get("whw_zerotouchonb_status_app.cgi", "?gmode=start", "gmode=START")
time.sleep(5)
for i in range(6):
    time.sleep(5)
    t = get("whw_zerotouchonb_status_app.cgi", "?gmode=poll", "gmode=poll%d" % (i+1))
    try:
        j = json.loads(t); bl = [(x.get("serialNo"), x.get("beaconStatus")) for x in (j.get("Beaconlist") or [])]
        print("     Beaconlist ret=%s %s" % (j.get("returnCode"), bl))
    except Exception: pass

print("\n== Beryl adopt watch 90s (crash-guarded) ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("pre-watch: UP=%s CRASH=%d" % (q("ubus list 2>/dev/null|grep -ac gl-mesh"), ba0))
q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1; ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
adopted = False
for i in range(9):
    time.sleep(10)
    rx = q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -1 | cut -c1-140")
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 160").replace("\n"," ")
    gl = q("tail -300 /var/log/gl-mesh | grep -aiE 'adding agent|got valid|PRECONFIG|on_pairing|SUCCESS' | tail -2")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = q("ubus list 2>/dev/null|grep -ac gl-mesh") == "1"
    print(" +%2ds up=%s crash=%d scan=[%s] i195RX=%s" % (10*(i+1), up, ba, st[:50], (rx[:80] or "-")))
    if gl: print("   gl-mesh: " + gl.replace("\n"," | ")[:160])
    if ba > ba0 or not up:
        print(" !! crash -> RE-BLOCK 195"); q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        sys.exit("guard failed; re-blocked")
    if topo: adopted = True; print(" >>> 195 IN GL TOPOLOGY!"); break
print("adopted=%s" % adopted)
try:
    j2 = json.loads(s.get(BASE + "/mesh_status_web_app.cgi", timeout=10).text.split("\r\n\r\n",1)[-1])
    print("195 final is_rgw:", json.dumps(j2.get("is_rgwSerialNo"))[:120], "root_info:", json.dumps(j2.get("root_info"))[:140])
except Exception as e: print("195 final re-read:", str(e)[:60])
print("DONE-L1ZT")


