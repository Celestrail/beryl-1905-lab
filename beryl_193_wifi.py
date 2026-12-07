"""Read 193's root-mode wifi (SSID + key) from 28.1 so the S9 can attach to 193's own network
and its Nokia app can target 193 directly (not Beryl's LAN). Also confirm 193's gatewayrdy/onboard."""
import os, sys, json, socket
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(2.0); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False

print("193 @ 28.1 443:", "OPEN" if t("192.168.28.1", 443) else "closed")
n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
print("login 28.1:", "OK" if n.login() else "FAIL")
if n.login():
    wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
    print("workMode:", wm)
    ms = n.get("mesh_status_web_app.cgi")
    print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo")))
    print("root_info:", json.dumps(ms.get("root_info"))[:200])
    print("gatewayrdy:", json.dumps(n.get("whw_gatewayrdy_status_app.cgi"))[:150])
    # wifi / ssid config
    for path in ("whw_wireless_status_app.cgi", "wireless_status_app.cgi",
                 "whw_wifi_status_app.cgi", "get_wifi_status_app.cgi",
                 "whw_wifi_config_app.cgi", "wifi_config_app.cgi"):
        try:
            r = n.get(path)
            if isinstance(r, dict) and r:
                print("\n-- %s --" % path)
                print(json.dumps(r)[:600])
        except Exception as e:
            print("\n-- %s ERR %s" % (path, str(e)[:60]))
    # the app's own gateway readiness + onb code it would present
    print("\n== 193 onb / zerotouch status (what the app would see) ==")
    for path in ("whw_zerotouchonb_status_app.cgi?gmode=get",
                 "whw_zerotouchonb_status_app.cgi?gmode=start",
                 "whw_zerotouchonb_status_app.cgi?gmode=poll"):
        try:
            r = n.get(path)
            print("%s -> %s" % (path, json.dumps(r)[:200] if isinstance(r, dict) else str(r)[:120]))
        except Exception as e:
            print("%s ERR %s" % (path, str(e)[:60]))
print("DONE")

