"""Locate 193's asset base (base href / manifest / static root), fetch main.*.js,
and extract the EXACT beacon-mode write call (cgi, verb, param name, value)."""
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

def get(n, path, tries=5):
    for _ in range(tries):
        try:
            r = n.s.get(n.base + path, timeout=20)
            if r.status_code == 200:
                return r.text
        except Exception:
            time.sleep(4)
    return None

n = fresh()
idx = get(n, "/")
print("index len:", len(idx) if idx else None)
# base href + asset prefixes
base = re.findall(r'<base[^>]*href=["\']([^"\']+)["\']', idx or "")
print("base href:", base)
# all script/link/asset urls with their prefixes
asseturls = re.findall(r'(?:src|href|url\()=["\']?(/[^"\')\s]+\.(?:js|css))', idx or "")
print("asset urls:", sorted(set(asseturls))[:20])
# common candidate roots for the bundle names we saw
roots = [m for m in re.findall(r'["\']([/a-zA-Z0-9_.-]*(?:static|assets|js|build)[/a-zA-Z0-9_.-]*)["\']', idx or "")]
print("root hints:", sorted(set(roots))[:20])

main_name = "main.d55f48477b4a6570.js"
candidates = [
    "/"+main_name,
    "/static/"+main_name, "/static/js/"+main_name, "/js/"+main_name,
    "/assets/"+main_name, "/build/"+main_name, "/app/"+main_name,
]
# also try with any discovered prefix
for p in sorted(set(roots + [])):
    if main_name.split(".")[0] in p or p.endswith("/"):
        candidates.append(p.rstrip("/")+"/"+main_name)
for cand in dict.fromkeys(candidates):
    js = get(n, cand)
    if js:
        print("\nFOUND %s len=%d" % (cand, len(js)))
        for pat in [r"whw_beacon_mode_app_web_app", r"setWorkMode", r"workMode", r"beaconMode", r"work_mode"]:
            for m2 in re.finditer(pat, js, re.I):
                i = m2.start()
                print("  [%s] ...%s..." % (pat, js[max(0,i-400):i+400].replace("\n"," ")[:700]))
                break
        break
    else:
        print("  miss", cand)
print("DONE")

