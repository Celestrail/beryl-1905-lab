"""Re-locate 193 (IP drifted after gl-mesh restart) + retry S9 ADB, then re-fire L1 zerotouch AddBeacon."""
import os, sys, time, json, socket, subprocess
import requests, urllib3, concurrent.futures as cf
urllib3.disable_warnings()

ADB = r"C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
PY = sys.executable

def probe(ip, port):
    try:
        s = socket.socket(); s.settimeout(1.5); s.connect((ip, port)); s.close(); return True
    except Exception:
        return False

print("=== S9 ADB sweep :5555 (8.x + 18.x) ===")
adb_ips = [ip for ip, ok in cf.ThreadPoolExecutor(40).map(
    lambda t: (t, probe(t, 5555)),
    ["192.168.8.%d" % i for i in range(150, 255)] + ["192.168.18.%d" % i for i in range(1, 255)]) if ok]
print("ADB :5555 open at:", adb_ips or "(none - S9 offline or on another subnet)")
r = subprocess.run([ADB, "devices"], capture_output=True, text=True, timeout=10)
print("(server state)\n" + r.stdout[:300])

print("\n=== sweep for 193's live mgmt IP (443) on 8.x + 18.x ===")
ips = ["192.168.8.%d" % i for i in range(150, 255)] + ["192.168.18.%d" % i for i in range(1, 255)] + ["192.168.8.193"]
open443 = [ip for ip, ok in cf.ThreadPoolExecutor(40).map(lambda t: (t, probe(t, 443)), ips) if ok]
print("443 open:", open443 or "(none)")

# find which is 193 (serial B28282)
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
H193 = None
for ip in open443:
    for pw in ("__NOKIA_UI_PASS__", "__PSK_CANDIDATE__"):
        n = Beacon2(ip, "admin", pw)
        try:
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
                print(ip, "serials:", sn, "| workMode:", n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode"))
                if "ALCLB2B28282" in sn:
                    H193 = ip
        except Exception as e:
            print(ip, "read err", str(e)[:60])
        if H193: break
    if H193: break
print("\n193 live at:", H193 or "NOT FOUND (still rebooting?)")

if H193:
    print("\n=== re-fire L1 zerotouch @ %s ===" % H193)
    code_list = []
    def code(m):
        print("[CODE] " + m); code_list.append(m)
    BASE = "https://" + H193
    PW = "__NOKIA_UI_PASS__"
    KY, PSK = "__KY_193__", "__PSK_1P__"
    BERYL, S195 = "a2831544f5fdb6ed", "ALCLB2A55934"
    s = requests.Session(); s.verify = False
    s.headers.update({"User-Agent": "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G)",
                      "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})
    r = s.get(BASE + "/login_app.cgi?chk", timeout=10)
    print("chk ->", r.status_code, r.text[:120])
    code("POST /login_app.cgi | name=admin&pswd=***&srip=  (L1 login)")
    r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
    print("login ->", r.status_code, "| cookie:", (r.headers.get("Set-Cookie") or "(none)")[:60])
    def post(cgi, body, label):
        code("POST /%s | %s" % (cgi, label))
        try:
            rr = s.post(BASE + "/" + cgi, data=body, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:150]))
        except Exception as e: print("   err:", str(e)[:80])
    def get(cgi, qs, label):
        code("GET  /%s%s | %s" % (cgi, qs, label))
        try:
            rr = s.get(BASE + "/" + cgi + qs, timeout=15)
            print("   -> %d %s" % (rr.status_code, rr.text.strip()[:150]))
        except Exception as e: print("   err:", str(e)[:80])
    post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BERYL, "AddBeacon Beryl(no-ALCL)")
    post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % S195, "AddBeacon 195")
    post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s&L1Key=%s&PreSharedKey=%s" % (BERYL, KY, PSK),
         "AddBeacon Beryl+L1Key+PSK")
    get("whw_zerotouchonb_status_app.cgi", "?gmode=start", "zerotouch start")
    time.sleep(3)
    for i in range(3):
        get("whw_zerotouchonb_status_app.cgi", "?gmode=poll", "zerotouch poll %d" % (i + 1))
        time.sleep(4)
    try:
        ms = s.get(BASE + "/mesh_status_web_app.cgi", timeout=15).json()
        print("\nis_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo"))[:160])
        print("root_info:", json.dumps(ms.get("root_info"))[:160])
    except Exception as e:
        print("mesh_status ERR", str(e)[:80])
    print("\nDONE - 193 at", H193, "| [CODE] lines logged above")





