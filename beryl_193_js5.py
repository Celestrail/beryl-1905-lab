"""Extract the exact setBridgemodeinfo payload: search main.js for every use of
'setBridgemodeinfo', 'bridgemode', and the _1 workMode class; show surrounding code."""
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
js = None
for _ in range(5):
    try:
        r = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
        if r.status_code == 200:
            js = r.text
            break
    except Exception:
        time.sleep(4)
        n = fresh()
if not js:
    print("bundle not fetched"); sys.exit(1)

def show(pat, ctx=500, maxhits=6):
    c = 0
    for m in re.finditer(pat, js):
        i = m.start()
        print("\n  [%s @%d] %s" % (pat[:40], i, js[max(0,i-ctx):i+ctx].replace("\n"," ")[:ctx*2]))
        c += 1
        if c >= maxhits:
            break
    if c == 0:
        print("\n  (%s: no hits)" % pat[:40])

show("setBridgemodeinfo", 700, 4)
show("bridgemode", 400, 6)
# the POST body: look for field names near the writer - 'whw_beacon_mode_app_web_app' POST
show("workMode\\s*[:=]", 350, 6)
# find any string constants that look like the two mode values near 'RGW'
show("'RGW'|\"RGW\"", 400, 5)
print("DONE")

