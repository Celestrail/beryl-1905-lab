"""195 @18.1 L1 (QR-set creds, login confirmed): AddBeacon SELF-serial (ALCLB2A55934) + gmode=start
= zeroTouchOnboardingStart = the DEMOTE+joiner trigger (per beryl_193_headless_demote recipe:
'gmode=start: zeroTouchOnboardingStart (the demote trigger)'). 195 exits OOB-ROOT, its i1905 agent
emits AP_AUTOCONFIGURATION_SEARCH, and Beryl's OPEN GL gate (precfg+guard, crash=0) adopts it.
Watch: 195 workMode flip + Beryl i1905d RX 0x0007 + gl-mesh adopt lines + topology. Crash-guarded."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import requests, urllib3
urllib3.disable_warnings()
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
BASE = "https://192.168.18.1"
SELF = "ALCLB2A55934"
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": "Dalvik/2.1.0 (Android 16)", "Accept-Charset": "UTF-8", "Content-Type": "application/x-www-form-urlencoded"})
s.get(BASE + "/login_app.cgi?chk", timeout=10)
r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
sc = r.headers.get("Set-Cookie", "")
pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
s.headers["Cookie"] = "; ".join(p for p in pairs if not p.startswith("err="))
print("L1 login 18.1 -> %d cookie: %s" % (r.status_code, s.headers.get("Cookie","")[:40]))
if "sid" not in sc: print("no L1 session - abort"); sys.exit(0)

def post(ep, data, label):
    try:
        rr = s.post(BASE + "/" + ep, data=data, timeout=12)
        t = rr.text.split("\r\n\r\n",1)[-1]
        print("%-34s -> %d %s" % (label, rr.status_code, t[:160].replace("\n"," ")))
        return t
    except Exception as e:
        print("%-34s -> ERR %s" % (label, str(e)[:70])); return ""
def get(ep, qs, label):
    try:
        rr = s.get(BASE + "/" + ep + qs, timeout=12)
        t = rr.text.split("\r\n\r\n",1)[-1]
        print("%-34s -> %d %s" % (label, rr.status_code, t[:160].replace("\n"," ")))
        return t
    except Exception as e:
        print("%-34s -> ERR %s" % (label, str(e)[:70])); return ""

print("\n== zerotouch: AddBeacon SELF -> start (demote+joiner trigger) ==")
post("whw_onboarding_app.cgi", "act=ConfigOnBoardFlag&onboardNew=0", "onboardNew=0")
t = post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % SELF, "AddBeacon SELF serial")
time.sleep(3)
get("whw_zerotouchonb_status_app.cgi", "?gmode=start", "gmode=start (DEMOTE TRIGGER)")
time.sleep(5)

print("\n== 4-min watch: 195 flip + Beryl adopt (crash-guarded) ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("baseline CRASH=%d" % ba0)
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
adopted = False; demoted = False
for i in range(24):
    time.sleep(10)
    # 195 side: workMode + root state (may drop during commit-reboot; tolerate)
    wm = None; irg = "?"
    try:
        ms = json.loads(s.get(BASE + "/mesh_status_web_app.cgi", timeout=8).text.split("\r\n\r\n",1)[-1])
        wm = ms.get("workMode"); irg = json.dumps(ms.get("is_rgwSerialNo"))[:70]
    except Exception: pass
    rx = q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -1 | cut -c1-140")
    gl = q("tail -500 /var/log/gl-mesh | grep -aiE 'adding agent|PRECONFIG|got valid|invalid format|on_pairing|SUCCESS|adopt' | tail -2")
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 140").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = q("ubus list 2>/dev/null|grep -ac gl-mesh") == "1"
    flag = ""
    if wm and wm != "RGW": demoted = True; flag = "  ** 195 workMode=%s (demoted off ROOT!)" % wm
    if rx or gl or topo:
        print(" t+%3ds 195[wm=%s isrgw=%s] | Beryl up=%s crash=%d RX=%s | scan=[%s] topo=%s%s" % (
            10*(i+1), wm, irg, up, ba, (rx[:70] or "-"), st[:40], topo, flag))
        if gl: print("        gl-mesh: " + gl.replace("\n"," | ")[:180])
    if ba > ba0 or not up:
        print(" !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo: adopted = True; print(" >>> 195 IN GL TOPOLOGY!"); break

print("\n== final ==")
print("adopted=%s demoted=%s | i195RX total=%s | wsc_total=%s | Beryl crash=%s | scan=%s | topo=%s" % (
    adopted, demoted, q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log"),
    q("grep -ac '0x0009\\|0x000c' /var/log/i1905d.log"),
    q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"),
    q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null|head -c 120").replace("\n"," "),
    q("ubus call gl-mesh get_topology 2>/dev/null|head -c 150").replace("\n"," ")))
try:
    ms = json.loads(s.get(BASE + "/mesh_status_web_app.cgi", timeout=8).text.split("\r\n\r\n",1)[-1])
    print("195 now: workMode=%s is_rgw=%s root=%s" % (ms.get("workMode"), json.dumps(ms.get("is_rgwSerialNo"))[:90], json.dumps(ms.get("root_info"))[:130]))
except Exception as e: print("195 re-read:", str(e)[:60])
print("DONE")


