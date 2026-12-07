"""Read 193's web UI beacon-mode page + JS to find the EXACT mode-switch call the UI makes.
The UI is the ground truth for param names/values."""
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

# 1) status cgi may reveal the toggle values the UI uses
try:
    d = n.get("whw_beacon_mode_app_status_web_app.cgi")
    print("==== beacon_mode_app_status ====")
    print(json.dumps(d, indent=1)[:2000])
except Exception as ex:
    print("status ERR", str(ex)[:60])

# 2) the main UI page - find beacon mode section + its JS handler
for path in ["/", "/index.html", "/whw_beacon_mode_app_status_web_app.cgi",
             "/whw_beacon_mode_app_web_app.cgi"]:
    try:
        r = n.s.get(n.base + path, timeout=15)
        txt = r.text
        if "beacon" in txt.lower() or "workmode" in txt.lower() or "work_mode" in txt.lower():
            print("\n==== page %s (mentions beacon/mode) len=%d ====" % (path, len(txt)))
            for m in re.finditer(r"(?i)(whw_beacon|workmode|work_mode|beaconmode|beacon_mode)[^<>]*", txt):
                print("  hit:", m.group(0)[:200])
            # find the JS that POSTs the mode change
            for m in re.finditer(r"(?is)(function[^{]*\{[^}]{0,400}whw_beacon[^}]{0,400}\})", txt):
                print("  fn:", m.group(0)[:600].replace("\n", " "))
    except Exception as ex:
        print("page %s ERR %s" % (path, str(ex)[:50]))

# 3) fetch referenced JS bundles
r = n.s.get(n.base + "/", timeout=15)
bundles = sorted(set(re.findall(r'src=["\']([^"\']+\.js[^"\']*)["\']', r.text)))
print("\nJS bundles on index:", bundles[:10])
for b in bundles[:6]:
    if b.startswith("http"):
        continue
    try:
        jr = n.s.get(n.base + b, timeout=15)
        jtxt = jr.text
        if "whw_beacon" in jtxt or "workMode" in jtxt or "work_mode" in jtxt:
            print("\n==== bundle %s has mode refs ====" % b)
            for m in re.finditer(r"(?i)[^;{}]{0,120}(whw_beacon|workmode|work_mode|setWorkMode|beaconmode)[^;{}]{0,160}", jtxt):
                print("  ->", m.group(0).replace("\n"," ")[:300])
    except Exception as ex:
        print("bundle %s ERR %s" % (b, str(ex)[:50]))
print("DONE")

