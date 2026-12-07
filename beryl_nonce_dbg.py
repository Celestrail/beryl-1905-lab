"""Debug the nonce app-login on 193: dump the RAW response of POST login_app.cgi?nonce so we can
see what it actually returns (404/HTML/redirect/JSON) and whether the L1 app channel moved."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

H = "192.168.8.193"
PW = "__NOKIA_UI_PASS__"
app = Beacon2(H, "admin", PW)
print("web login:", "OK" if app.login() else "FAIL")

for ep in ("login_app.cgi?nonce", "login_app.cgi?chk", "websoc_session_web_app.cgi"):
    try:
        r = app.s.post(app.base + "/" + ep, data="userName=admin", timeout=15)
        print("\n== POST /%s ==" % ep)
        print("status:", r.status_code, "| content-type:", r.headers.get("Content-Type"))
        print("Set-Cookie:", (r.headers.get("Set-Cookie") or "")[:90])
        print("body:", r.text[:300])
    except Exception as e:
        print(ep, "ERR:", str(e)[:90])

# also try GET variants (some firmware uses GET for the nonce challenge)
for ep in ("login_app.cgi?nonce", "login_app.cgi?chk"):
    try:
        r = app.s.get(app.base + "/" + ep, timeout=15)
        print("\n== GET /%s ==" % ep)
        print("status:", r.status_code, "| body:", r.text[:200])
    except Exception as e:
        print("GET", ep, "ERR:", str(e)[:80])
print("\nDONE")

