"""Fetch 193's beacon-mode JS under /web_whw/ and extract the exact mode-write call."""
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

for name in ["main.d55f48477b4a6570.js", "scripts.16e73a4670354e5b.js"]:
    js = None
    for _ in range(5):
        try:
            r = n.s.get(n.base + "/web_whw/" + name, timeout=25)
            if r.status_code == 200:
                js = r.text
                break
        except Exception:
            time.sleep(4)
            n = fresh()
    if not js:
        print("bundle %s not fetched (404/drop)" % name)
        continue
    print("==== %s len=%d ====" % (name, len(js)))
    pats = ["whw_beacon_mode_app_web_app", "whw_beacon_mode", "setWorkMode", "workMode",
            "beaconMode", "work_mode", "getWorkMode", "RGW", "AP_AGENT"]
    hits = 0
    for p in pats:
        for m in re.finditer(re.escape(p), js):
            i = m.start()
            seg = js[max(0,i-350):i+350].replace("\n"," ")
            print("\n  [%s] ...%s..." % (p, seg[:650]))
            hits += 1
            if hits > 14:
                break
        if hits > 14:
            break
    if hits == 0:
        print("  (no mode refs in this bundle)")
print("DONE")

