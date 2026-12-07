"""Fetch 193's main JS bundle (correct path) and extract the exact beacon-mode
toggle call the UI makes - param name, value, and endpoint."""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    for _ in range(3):
        n = Beacon2(host, user, pw)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

n = fresh()
if not n:
    print("no session"); sys.exit(1)

bundles = ["main.d55f48477b4a6570.js", "scripts.16e73a4670354e5b.js"]
for b in bundles:
    path = "/" + b
    got = False
    for attempt in range(4):
        m = fresh()
        if not m: break
        try:
            r = m.s.get(m.base + path, timeout=20)
            jtxt = r.text
            got = True
            print("==== %s (HTTP %d, len %d) ====" % (path, r.status_code, len(jtxt)))
            # find beacon-mode related segments
            for pat in [r"[^\"'`;{}]{0,150}whw_beacon_mode_app_web_app[^\"'`;{}]{0,200}",
                        r"[^\"'`;{}]{0,120}setWorkMode[^\"'`;{}]{0,200}",
                        r"[^\"'`;{}]{0,120}workMode[^\"'`;{}]{0,200}",
                        r"[^\"'`;{}]{0,120}beaconMode[^\"'`;{}]{0,200}"]:
                for m2 in re.finditer(pat, jtxt, re.I):
                    s = m2.group(0).replace("\n"," ")
                    print("  ref:", s[:340])
            # context around the cgi literal
            i = jtxt.find("whw_beacon_mode_app_web_app")
            if i >= 0:
                print("\n  CTX:", jtxt[max(0,i-500):i+500].replace("\n"," ")[:1000])
            break
        except Exception as ex:
            print("bundle %s attempt %d ERR %s" % (path, attempt+1, str(ex)[:60]))
            time.sleep(4)
    if not got:
        print("could not fetch", path)
print("DONE")

