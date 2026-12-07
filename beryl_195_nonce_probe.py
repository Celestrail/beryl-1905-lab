import sys, os, json
sys.path.insert(0, os.getcwd())
# 1) does 195 expose the encrypted-app ?nonce endpoint like 193 did?
try:
    from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
    print("nokia_beacon2 helpers: OK (Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64)")
except Exception as e:
    print("nokia_beacon2 import ERR:", str(e)[:120])

import requests, urllib3
urllib3.disable_warnings()
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent":"Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G)","Content-Type":"application/x-www-form-urlencoded","Cookie":";"})
for ep in ("login_app.cgi?nonce","login_app.cgi?chk","login_web_app.cgi?nonce"):
    try:
        r = s.get("https://192.168.8.195/"+ep, data={"userName":"admin"}, timeout=12)
        print("%-24s -> %d %s" % (ep, r.status_code, r.text[:160].replace("\n"," ")))
    except Exception as e:
        print(ep, "ERR", str(e)[:80])
print("PROBE DONE")
