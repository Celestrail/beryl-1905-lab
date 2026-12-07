"""HEADLESS 193 demote attempt via the now-unlocked L1 session, + Beryl i1905d watch.

Steps:
 1. L1 login to 193 (plain name/pswd) -> sid/lsid cookies
 2. gmode=get  : current Beaconlist / is_rgw / workMode
 3. gmode=start: zeroTouchOnboardingStart (the demote trigger)
 4. poll gmode=poll every 5s for ~90s, printing returnCode + Beaconlist
 5. tail Beryl /var/log/i1905d.log for ALCLB2B28282 0x0007/0x0008,
    and prplmesh conn_map + wpslist
"""
import os, sys, json, time
import requests, urllib3
urllib3.disable_warnings()
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

H = "192.168.8.193"; BASE = "https://" + H
PW = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
UA = "Dalvik/2.1.0 (Android 16)"
SERIAL = "ALCLB2B28282"

s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded"})

def run1(cmd, t=20):
    rc, out, err = b.run(cmd, t)
    return (out or "").strip()

def l1login():
    s.get(BASE + "/login_app.cgi?chk", timeout=10)
    r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
    sc = r.headers.get("Set-Cookie", "")
    pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
    pairs = [p for p in pairs if not p.startswith("err=")]
    s.headers["Cookie"] = "; ".join(pairs)
    return r.status_code

def q(cgi, qs=""):
    try:
        rr = s.get(BASE + cgi + qs, timeout=10)
        return rr.status_code, rr.text
    except Exception as e:
        return -1, str(e)[:60]

print("== L1 login ==")
print("login ->", l1login(), "| cookie:", s.headers.get("Cookie", "")[:60])

print("\n== 2) gmode=get (before) ==")
sc, body = q("/whw_zerotouchonb_status_app.cgi", "?gmode=get")
print(sc, body[:300])

# 193 self-root state
try:
    ms = s.get(BASE + "/mesh_status_web_app.cgi", timeout=10).json()
    print("is_rgw:", json.dumps(ms.get("is_rgwSerialNo"))[:120],
          "| workMode:", ms.get("workMode"), "| root_info:", json.dumps(ms.get("root_info"))[:120])
except Exception as e:
    print("mesh_status ERR", str(e)[:60])

print("\n== 3) AddBeacon (register self as target, so start has a reachable beacon) ==")
try:
    rr = s.post(BASE + "/whw_zerotouchonb_app.cgi",
                data="act=AddBeacon&BeaconSrn=%s" % SERIAL, timeout=10)
    print("AddBeacon self ->", rr.status_code, rr.text[:120])
except Exception as e:
    print("AddBeacon ERR", str(e)[:60])

print("\n== 4) gmode=start (DEMOTe trigger) ==")
sc, body = q("/whw_zerotouchonb_status_app.cgi", "?gmode=start")
print(sc, body[:200])

print("\n== 5) poll gmode=poll x90s ==")
for i in range(18):
    time.sleep(5)
    sc, body = q("/whw_zerotouchonb_status_app.cgi", "?gmode=poll")
    try:
        j = json.loads(body)
        bl = j.get("Beaconlist", [])
        bls = [(x.get("serialNo"), x.get("beaconStatus")) for x in bl]
        print("%02d ret=%s beaconlist=%s" % (i + 1, j.get("returnCode"), bls))
    except Exception:
        print("%02d ret=%s raw=%s" % (i + 1, sc, body[:80]))
    # check 193 self-root live
    try:
        ms = s.get(BASE + "/mesh_status_web_app.cgi", timeout=8).json()
        irg = json.dumps(ms.get("is_rgwSerialNo"))
        print("     is_rgw now:", irg, "| mode:", ms.get("workMode"))
    except Exception:
        pass

print("\n== Beryl i1905d: 193 serial 0x0007/0x0008 ==")
print(run1("tail -60 /var/log/i1905d.log | grep -iE 'B2B28282|0x0007|0x0008|autoconfig|onboard' | tail -25"))
print("\n== Beryl conn_map ==")
print(run1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | head -30"))
print("\n== Beryl wpslist ==")
print(run1("/opt/prplmesh/bin/prplmesh_cli -c wpslist 2>/dev/null | head -20"))
print("\nDONE")

