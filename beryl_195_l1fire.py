"""195 genuine-join fire (193-archived L1 zerotouch recipe, adapted):
  L1 login_app.cgi (sticker P) -> sid/lsid
  POST whw_zerotouchonb_app.cgi  act=AddBeacon&BeaconSrn=<BERYL serial a2831544f5fdb6ed>
       (+ L1Key=__WIFI_KEY_195__ & PreSharedKey=__PSK_1P__ variant - 195's sticker KY/1P)
  GET  whw_zerotouchonb_status_app.cgi?gmode=start
  poll gmode=poll x6
Then Beryl: trigger_onbd_scan + 2min watch for i1905d RX e0:1f + gl-mesh verdicts.
"""
import os, sys, time, json
import requests, urllib3
urllib3.disable_warnings()

H = "192.168.8.195"
BASE = "https://" + H
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
PW = os.environ.get("N195_P", "__PSK_CANDIDATE__")      # sticker (P)
KY = os.environ.get("N195_KY", "__WIFI_KEY_195__")     # sticker (KY)
PSK = os.environ.get("N195_1P", "__PSK_1P__") # sticker (1P)
BERYL_SRN = "a2831544f5fdb6ed"                   # Beryl serial (the root to claim)

def code(m): print("[CODE] " + m)

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})

print("== [1] 195 L1 login ==")
r = s.get(BASE + "/login_app.cgi?chk", timeout=10)
print("chk:", r.status_code, r.text[:120])
code("POST /login_app.cgi | name=admin&pswd=<P>&srip=  (L1 login)")
r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=12)
sc = r.headers.get("Set-Cookie", "")
print("login ->", r.status_code, "| cookie:", sc[:90] or "(none)")
print("body:", r.text[:200])

def post(cgi, body, label):
    code("POST /%s | %s" % (cgi, label))
    try:
        r = s.post(BASE + "/" + cgi, data=body, timeout=15)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:200]))
        return r
    except Exception as e:
        print("   ERR", str(e)[:80]); return None

def get(cgi, qs):
    code("GET  /%s%s" % (cgi, qs))
    try:
        r = s.get(BASE + "/" + cgi + qs, timeout=15)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:200]))
        return r
    except Exception as e:
        print("   ERR", str(e)[:80]); return None

print("\n== [2] zerotouch onboarding: claim BERYL as root ==")
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL_SRN,
     "act=AddBeacon&BeaconSrn=" + BERYL_SRN + "  (Beryl)")
post("whw_zerotouchonb_app.cgi",
     "act=AddBeacon&BeaconSrn=%s&L1Key=%s&PreSharedKey=%s" % (BERYL_SRN, KY, PSK),
     "act=AddBeacon&BeaconSrn=Beryl&L1Key=***&PreSharedKey=*** (195 KY/1P)")

print("\n== [3] start + poll zerotouch onboarding ==")
get("whw_zerotouchonb_status_app.cgi", "?gmode=start")
time.sleep(3)
for i in range(5):
    get("whw_zerotouchonb_status_app.cgi", "?gmode=poll")
    time.sleep(5)

print("\n== [4] 195 state ==")
try:
    ms = s.get(BASE + "/mesh_status_web_app.cgi", timeout=15).json()
    print("mesh_status:", json.dumps(ms)[:400])
except Exception as e:
    print("mesh_status ERR:", str(e)[:100])
try:
    wm = s.get(BASE + "/whw_beacon_mode_app.cgi?getWorkMode", timeout=15)
    print("workMode:", wm.text[:200])
except Exception as e:
    print("workMode ERR:", str(e)[:80])

print("\n== [5] BERYL: open window + 2min watch for the genuine join ==")
sys.path.insert(0, os.getcwd())
import gl_router as G, hashlib as hl
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hl.sha256(
        ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")
try: print("trigger_onbd_scan ->", brpc("trigger_onbd_scan", {}))
except Exception as e: print("trigger exc:", str(e)[:80])
print("onbd_code:", json.dumps(brpc("get_onbd_code", {})))
from beryl_ssh import BerylSSH
bb = BerylSSH()
def bsh(cmd, t=15):
    try:
        rc, out, err = bb.run(cmd, timeout=t); return (out or "").strip()
    except Exception: return ""
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
seen = 0
for i in range(24):
    time.sleep(5)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f'" % mk_i, t=12)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|scan (started|finished)|topolog|join'" % mk_m, t=12)
    if rx:
        seen += 1
        print("[%2ds] i1905d RX(195): %s" % (5 * (i + 1), rx[-300:]))
    if gl: print("[%2ds] gl-mesh: %s" % (5 * (i + 1), gl[-400:]))
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=12) or mk_i)
    mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null", t=12) or mk_m)
w = brpc("get_wps_status", {})
print("wpslist:", json.dumps(w)[:400])
print("GENUINE 195 i1905 frames seen: %d" % seen)
bb.close()
print("DONE")




