"""Find the exact <script src> values from 193's index, fetch the beacon-mode bundle
from its real path, extract the mode-switch AJAX call + payload (param name + value)."""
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

def getpath(m, path, tries=5):
    for _ in range(tries):
        mm = fresh() or m
        if not mm: return None
        try:
            r = mm.s.get(mm.base + path, timeout=20)
            if r.status_code == 200:
                return r.text
        except Exception:
            time.sleep(4)
    return None

n = fresh()
idx = getpath(n, "/")
if not idx:
    print("index unreachable"); sys.exit(1)
# exact src values, preserving any path prefix
srcs = re.findall(r'<script[^>]*\bsrc=["\']([^"\']+)["\']', idx)
print("script srcs:", srcs)
# also inline handlers
for m2 in re.finditer(r"(?i)(whw_beacon_mode|workmode|work_mode|beaconmode)[^<>]{0,160}", idx):
    print("inline:", m2.group(0)[:200])

for s in srcs:
    path = s if s.startswith("/") else "/"+s
    js = getpath(n, path)
    if js is None:
        print("bundle %s unreachable" % path); continue
    print("\n==== %s len=%d ====" % (path, len(js)))
    found = False
    for pat in [r"whw_beacon_mode_app_web_app", r"setWorkMode", r"workMode", r"beaconMode", r"beacon_mode"]:
        for m3 in re.finditer(pat, js, re.I):
            i = m3.start()
            seg = js[max(0,i-450):i+450].replace("\n"," ")
            print("  [%s] ...%s..." % (pat, seg[:800]))
            found = True
            break
    if not found:
        print("  (no beacon-mode refs in this bundle)")
print("DONE")

