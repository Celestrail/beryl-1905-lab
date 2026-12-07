"""Wider param-name sweep on whw_beacon_mode_app_web_app.cgi + fetch UI JS for
the exact beacon-mode setter call."""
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

def post(n, url, data):
    try:
        r = n.s.post(n.base + url, data=data, timeout=15)
        return r.status_code, r.text.strip()[:200]
    except Exception as ex:
        return -1, "ERR:"+str(ex)[:50]

# A) more candidates
cands = [
    "?do_config_glb&workMode=AP",
    "?do_config_glb&beaconMode=AP",
    "?do_config_glb",
    "?set_glb&workMode=AP",
    "?config&workMode=AP",
    "?do_config&workMode=AP",
    "?setWorkMode=ap",
    "?setWorkMode=client",
    "?setWorkMode=0",
    "?setWorkMode=1",
    "?setWorkMode=2",
    "?beaconMode=AP",
    "?mode=AP",
    "?wmode=AP",
    "?op=AP",
]
for q in cands:
    n = fresh()
    if not n:
        print("%-32s -> no session" % q); time.sleep(2); continue
    code, body = post(n, "/whw_beacon_mode_app_web_app.cgi" + q, "csrf_token=%s" % n.token)
    flag = ""
    if '"result":0' in body: flag = "  <<<< SUCCESS"
    print("%-32s -> %s : %s%s" % (q, code, body[:120], flag))
    if '"result":0' in body:
        time.sleep(4)
        m = fresh()
        try:
            print("   workMode now:", m.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        except Exception:
            pass
        break

# B) find the setter in the UI JS
print("\n==== JS hunt ====")
n = fresh()
if n:
    # index/app js likely at /static/... ; try a couple known Nokia paths
    for p in ["/whw_beacon_mode_app_web_app.cgi?get", "/static/js/main.js", "/js/main.js"]:
        code, body = post(n, p, "csrf_token=%s" % n.token)
        if code == 200 and "cgi" not in p:
            print("fetched", p, "len", len(body))
            for m in re.finditer(r"[^\"']*whw_beacon_mode[^\"']*", body):
                print("  ref:", m.group(0))
            if "beacon" in body.lower():
                seg = body.lower()
                i = seg.find("beacon")
                print("  ctx:", body[max(0,i-300):i+500].replace("\n"," ")[:800])
print("DONE")

