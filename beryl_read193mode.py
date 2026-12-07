"""Read 193's live mode: locate its GUI, then whw_beacon_mode / gatewayrdy / zerotouch / onb code."""
import os, sys, socket, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(1.0); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False

homes = ["192.168.8.193", "192.168.18.193", "192.168.18.1", "192.168.8.1"]
up = [ip for ip in homes if t(ip, 443)]
print("193 GUI 443-open homes:", up or "(none on 8.193/18.193/18.1)")

pw = "__NOKIA_UI_PASS__"
for ip in up:
    if ip == "192.168.8.1":
        continue
    n = Beacon2(ip, "admin", pw)
    try:
        if not n.login():
            print(ip, "login fail; trying 195 creds")
            n = Beacon2(ip, "admin", "__PSK_CANDIDATE__")
            if not n.login():
                print(ip, "both logins fail")
                continue
        print("\n######## 193 at", ip, "########")
        for label, path in [
            ("workMode (beacon_mode)", "whw_beacon_mode_app.cgi?getWorkMode"),
            ("gatewayrdy", "whw_gatewayrdy_status_app.cgi"),
            ("zerotouch get", "whw_zerotouchonb_status_app.cgi?gmode=get"),
            ("onb status", "whw_onboarding_status_app.cgi"),
            ("mesh_status", "mesh_status_web_app.cgi"),
        ]:
            try:
                d = n.get(path)
                print("%-22s -> %s" % (label, json.dumps(d)[:260]))
            except Exception as e:
                print("%-22s ERR %s" % (label, str(e)[:70]))
        break
    except Exception as e:
        print(ip, "connect err", str(e)[:100])


