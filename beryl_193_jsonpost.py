"""Empirical JSON/form sweep on 193's mode writer (whw_beacon_mode_app_web_app.cgi).
Writer is POST_CSRF with a JSON object payload (per main.js). Try body shapes x values,
re-check getWorkMode after any result:0. Also try form-encoded with the same values."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
WRITER = "/whw_beacon_mode_app_web_app.cgi"
STATUS = "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode"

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

def get_wm():
    for _ in range(4):
        n = fresh()
        if not n:
            time.sleep(3); continue
        try:
            return n.get(STATUS).get("workMode")
        except Exception:
            time.sleep(3)
    return "UNREACHABLE"

def post_json(body_str):
    n = fresh()
    if not n:
        return -1, "no session"
    for _ in range(4):
        try:
            r = n.s.post(n.base + WRITER, data=body_str,
                         headers={"Content-Type": "application/json"}, timeout=15)
            return r.status_code, r.text.strip()[:200]
        except Exception as ex:
            time.sleep(4); n = fresh()
            if not n:
                return -1, "gave up"
    return -1, "gave up"

vals = ["AP", "AP_MODE", "AP_AGENT", "AGENT", "BSS", "STA", "ap", "2", "1", "0"]
fieldnames = ["workMode", "beaconMode", "work_mode", "bridgemode", "mode"]

print("workMode now:", get_wm())
flipped = False
# 1) JSON body
for f in fieldnames:
    for v in vals:
        body = json.dumps({f: v})
        c, b = post_json(body)
        mark = ""
        if c == 200 and '"result":0' in b:
            mark = "  <<< ACCEPTED"
            time.sleep(5)
            wm = get_wm()
            mark += "  -> workMode now: %s" % wm
            if wm != "RGW":
                flipped = True
        elif c != -1 and '"reason":6' not in b:
            mark = "  <<< UNUSUAL"
        print("JSON %-10s=%-8s -> %s : %s%s" % (f, v, c, b[:90], mark))
        if flipped:
            break
    if flipped:
        break

# 2) form-encoded with csrf (the POST_CSRF variant)
if not flipped:
    for f in ["workMode", "beaconMode", "work_mode"]:
        for v in ["AP", "AP_AGENT", "AGENT", "AP_MODE"]:
            n = fresh()
            if not n:
                print("form %s=%s no session" % (f, v)); continue
            try:
                r = n.s.post(n.base + WRITER,
                             data="csrf_token=%s&%s=%s" % (n.token, f, v), timeout=15)
                b = r.text.strip()[:150]
                mark = ""
                if '"result":0' in b:
                    time.sleep(5); wm = get_wm()
                    mark = " <<< ACCEPTED -> workMode now: %s" % wm
                    if wm != "RGW":
                        flipped = True
                print("form %s=%-8s -> %s : %s%s" % (f, v, r.status_code, b[:90], mark))
            except Exception as ex:
                print("form %s=%s ERR %s" % (f, v, str(ex)[:50]))
            if flipped:
                break
        if flipped:
            break

print("\nFLIPPED:", flipped, "| final workMode:", get_wm())
print("DONE")

