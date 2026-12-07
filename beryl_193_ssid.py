"""Find 193's SSID+key: (A) grep the decompiled app JS for the real wireless-ssid CGI name,
(B) fire that CGI at 193 @ 28.1, (C) also try the common Nokia names + the app's L1 caps CGI.
Gives us the wifi to attach the S9 to."""
import os, sys, json, re, glob
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

# A) real CGI names for wifi/ssid/wireless from the app's CGI map
d = r"E:\backup-j-drive-20261126\novel-writing\nokia_apk\assets\public"
names = set()
for f in glob.glob(os.path.join(d, "chunk-O5UGQCOY.js")):
    txt = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'"([a-z0-9_]*(?:wireless|wifi|ssid|wire)[a-z0-9_]*)\s*:\s*"?([a-z0-9_]+\.cgi)"?', txt):
        names.add((m.group(1), m.group(2)))
    # also bare cgi names mentioning wifi/wireless/ssid
    for m in re.finditer(r'([a-z0-9_]*(?:wireless|wifi|ssid|wlcc|country)[a-z0-9_]*\.cgi)', txt):
        names.add((None, m.group(1)))
cand = sorted({c for _, c in names if c})
print("A) candidate wifi/wireless/ssid CGIs from app JS:")
for c in cand: print("   ", c)

# B) fire them + known-good names at 193
print("\nB) querying 193 @ 28.1 for its SSID/key")
n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
print("login 28.1:", "OK" if n.login() else "FAIL")
if n.login():
    tried = list(dict.fromkeys(cand + [
        "whw_wireless_app.cgi", "whw_wireless_status_app.cgi", "whw_wifi_app.cgi",
        "whw_wifi_status_app.cgi", "whw_get_wifi_status_app.cgi", "whw_ssids_app.cgi",
        "whw_wlan_status_app.cgi", "whw_wireless_config_app.cgi", "whw_wlcc_status_app.cgi",
        "whw_zerotouchonb_status_app.cgi?gmode=get"]))
    for c in tried:
        try:
            r = n.get(c)
            if isinstance(r, dict) and "_raw" not in r and r:
                print("\n-- %s ->" % c)
                print(json.dumps(r)[:700])
            else:
                raw = r.get("_raw","") if isinstance(r,dict) else ""
                tag = "404" if "404" in raw else "?"
                # print non-404 raws
                if tag != "404":
                    print("== %s -> %s" % (c, str(r)[:150]))
        except Exception as e:
            pass
    # dump the keys of whatever worked by scanning a broad status CGI
    print("\nC) broad scan for ssid/wpa2 keys in any app status CGI")
    for c in ["main_web_app.cgi","device_status_app.cgi","whw_main_status_app.cgi","index_app.cgi"]:
        try:
            r = n.get(c)
            if isinstance(r, dict):
                flat = json.dumps(r)
                for kw in ("ssid","wpaKey","wpa_key","keyPassphrase","wireless","SSID","wps"):
                    i = flat.find(kw)
                    if i>=0:
                        print("   %s ~ %s ..." % (c, flat[max(0,i-20):i+120]))
                        break
        except Exception:
            pass
print("DONE")

