import requests, warnings, sys, os
warnings.filterwarnings("ignore")
sys.path.insert(0, os.getcwd())
import nokia_beacon2 as nb

HOST = "192.168.18.1"   # 193 re-provisioned as root router
b = nb.Beacon2(HOST, "admin", "__NOKIA_UI_PASS__")
d = b.login()
s = b.s; s.verify = False
sid = d.get("sid")
print("enc login:", "ok" if sid else "FAIL", str(d)[:80])
try:
    r = s.post("https://%s/login_app.cgi" % HOST, data="name=admin&pswd=__NOKIA_UI_PASS__&srip=", timeout=20)
    j = r.json(); ck = "%s; %s" % (j["cookie"]["sid"], j["cookie"]["lsid"])
    print("L1 login:", "ok" if j.get("result") == 0 else "FAIL", str(j)[:80])
except Exception as e:
    ck = "sid=" + sid
    print("L1 login err:", str(e)[:60])
H = {"Cookie": ck}
for path in ["whw_zerotouchonb_status_app.cgi?gmode=get", "whw_gatewayrdy_status_app.cgi", "wlan_list_app.cgi"]:
    try:
        rr = s.get("https://%s/%s" % (HOST, path), headers=H, timeout=15)
        print("\n=== %s -> %d (%dB) ===" % (path, rr.status_code, len(rr.text)))
        print(rr.text[:700])
    except Exception as e:
        print(path, "ERR", str(e)[:60])

