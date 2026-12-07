"""195 @18.1 (OOB-ROOT, QR-set creds): L1 app session -> AddBeacon ALCLB2PC0001 (valid Nokia format,
per 193-success recipe) -> gmode=start (zeroTouchOnboardingStart = demote+joiner arm) -> poll;
Beryl side 3-min crash-guarded watch for 195 0x0007 SEARCH + GL adopt + topology.
Fallback noted (not fired): BSGS PC-beacon blast from br-lan per beryl_193_pc01_rerun.py if beaconStatus stuck NotDetected."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import requests, urllib3
urllib3.disable_warnings()
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
HOST = "192.168.18.1"; BASE = "https://" + HOST
PC01 = "ALCLB2PC0001"
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": "Dalvik/2.1.0 (Android 16)", "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded"})
s.get(BASE + "/login_app.cgi?chk", timeout=10)
r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
sc = r.headers.get("Set-Cookie", "")
pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
s.headers["Cookie"] = "; ".join(p for p in pairs if not p.startswith("err="))
print("L1 login 18.1 -> %d cookie: %s" % (r.status_code, s.headers.get("Cookie","")[:50]))
if "sid" not in sc: print("no L1 session - abort"); sys.exit(0)

def post(ep, data, label):
    try:
        rr = s.post(BASE + "/" + ep, data=data, timeout=12)
        t = rr.text.split("\r\n\r\n",1)[-1]
        print("%-30s -> %d %s" % (label, rr.status_code, t[:150].replace("\n"," ")))
        return t
    except Exception as e: print("%-30s -> ERR %s" % (label, str(e)[:60])); return ""

print("== zerotouch: AddBeacon PC01 -> start ==")
post("whw_onboarding_app.cgi", "act=ConfigOnBoardFlag&onboardNew=0", "onboardNew=0")
t = post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % PC01, "AddBeacon PC01")
ok_add = '"result":0' in t
time.sleep(3)
post("whw_zerotouchonb_status_app.cgi", "gmode=start", "gmode=start (GET)")
time.sleep(5)

print("\n== 195 poll + Beryl crash-guarded watch (3 min) ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("baseline: CRASH=%d" % ba0)
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
adopted = False; last_bl = None
for i in range(18):
    time.sleep(10)
    try:
        t2 = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=10).text.split("\r\n\r\n",1)[-1]
        j = json.loads(t2); bl = (j.get("Beaconlist") or [{}])
        bls = [(x.get("serialNo"), x.get("beaconStatus")) for x in bl]
        ret = j.get("returnCode"); connected = j.get("connectedBeacons"); notconn = j.get("notConnectedBeacons")
    except Exception:
        bls = []; ret = "?"; connected = "?"; notconn = "?"
    if bls != last_bl:
        print(" t+%3ds 195 zt: ret=%s conn=%s notconn=%s beaconlist=%s" % (10*(i+1), ret, connected, notconn, bls)); last_bl = bls
    rx = q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -1 | cut -c1-140")
    wsc = q("grep -ac '0x0009\\|0x000c' /var/log/i1905d.log")
    gl = q("tail -400 /var/log/gl-mesh | grep -aiE 'adding agent|PRECONFIG|got valid|on_pairing|SUCCESS' | tail -2")
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 140").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = q("ubus list 2>/dev/null|grep -ac gl-mesh") == "1"
    if rx or gl or topo:
        print(" t+%3ds Beryl: up=%s crash=%d i195RX=%s | scan=[%s] | wsc_total=%s | topo=%s" % (10*(i+1), up, ba, (rx[:90] or "-"), st[:45], wsc, topo))
        if gl: print("        gl-mesh: " + gl.replace("\n"," | ")[:200])
    if ba > ba0 or not up:
        print(" !! crash -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo: adopted = True; print(" >>> 195 IN GL TOPOLOGY!"); break
    if not ok_add and i == 0:
        print(" (AddBeacon was rejected -> gmode=start likely 424 again; check 195 beacon table state above)")

print("\n== final ==")
print("adopted=%s | 195 zt last=%s | wsc_total=%s | Beryl crash=%s | scan=%s | topo=%s" % (
    adopted, json.dumps(last_bl)[:140], q("grep -ac '0x0009\\|0x000c' /var/log/i1905d.log"),
    q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"),
    q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null|head -c 120").replace("\n"," "),
    q("ubus call gl-mesh get_topology 2>/dev/null|head -c 120").replace("\n"," ")))
try:
    ms = json.loads(s.get(BASE + "/mesh_status_web_app.cgi", timeout=10).text.split("\r\n\r\n",1)[-1])
    print("195 now: workMode=%s is_rgw=%s root_info=%s" % (
        ms.get("workMode"), json.dumps(ms.get("is_rgwSerialNo"))[:90], json.dumps(ms.get("root_info"))[:140]))
except Exception as e: print("195 re-read:", str(e)[:60])
print("NEXT IF STUCK: BSGS PC-beacon blast (193 recipe) so PC01 entry flips Detected -> 195 completes zero-touch -> i1905 -> Beryl GL adopt.")
print("DONE")


