"""Diagnose login_app.cgi?nonce on 18.1: raw status/body/headers; compare login_web_app; test
every app-L1 variant; print Beryl nonce. No state change."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import requests, urllib3
urllib3.disable_warnings()
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
HOST = "192.168.18.1"

def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
print("Beryl onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA2 onbd_code | head -3").replace("\n"," "))

s = requests.Session(); s.verify = False
for cgi in ["login_app.cgi", "login_app.cgi?nonce", "login_web_app.cgi?nonce", "login_web_app.cgi",
            "l1_login_app.cgi?nonce", "app_login_app.cgi?nonce", "websoc_session_web_app.cgi?nonce"]:
    try:
        r = s.post("https://%s/%s" % (HOST, cgi), data="userName=admin", timeout=12)
        ct = r.headers.get("content-type","")
        body = r.text[:300].replace("\n"," ")
        print("POST /%-28s -> %d ct=%s body=%s" % ("/"+cgi, r.status_code, ct[:20], body))
    except Exception as e:
        print("POST /%-28s -> ERR %s" % ("/"+cgi, str(e)[:70]))
# if nonce JSON came back anywhere, show its keys
print("DONE")

