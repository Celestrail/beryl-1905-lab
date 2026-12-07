import sys, os, json, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.getcwd())
import nokia_beacon2 as nb
import requests

HOST = "192.168.18.195"
b = nb.Beacon2(HOST, "admin", "__PSK_CANDIDATE__")
d = b.login()
print("enc login 195:", "ok" if d.get("sid") else "FAIL", str(d)[:100])
s = b.s; s.verify = False
try:
    r = s.post("https://%s/login_app.cgi" % HOST, data="name=admin&pswd=__PSK_CANDIDATE__&srip=", timeout=20)
    j = r.json()
    ck = "%s; %s" % (j.get("cookie", {}).get("sid", ""), j.get("cookie", {}).get("lsid", ""))
    print("L1 login 195:", "ok" if j.get("result") == 0 else "FAIL", str(j)[:120])
except Exception as e:
    ck = "sid=" + d.get("sid", "")
    print("L1 login 195 ERR:", str(e)[:80])
H = {"Cookie": ck}
for p in [
    "login_app.cgi?chk",
    "whw_gatewayrdy_status_app.cgi",
    "whw_zerotouchonb_status_app.cgi?gmode=get",
    "whw_zerotouchonb_status_app.cgi?gmode=pol",
    "whw_beacon_mode_app.cgi?getWorkMode",
    "whw_onboarding_status_app.cgi",
    "get_devmap_cap_status_app.cgi",
]:
    try:
        rr = s.get("https://%s/%s" % (HOST, p), headers=H, timeout=15)
        print("\n=== 195 %s -> %d (%dB) ===" % (p, rr.status_code, len(rr.text)))
        print(rr.text[:500])
    except Exception as e:
        print(p, "ERR", str(e)[:60])

