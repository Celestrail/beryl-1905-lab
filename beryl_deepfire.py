"""Fire the DEEP factory reset on 193 (via 18.1 UI), then classify: real wipe (outage) vs admin no-op.
UI-verified payload: POST /restore_web_app.cgi?deep_factory  body: csrf_token=<tok>&data=
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

def probe(host):
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            try:
                ri = n.get("mesh_status_web_app.cgi").get("root_info")
                return "UP root=%s" % ri
            except Exception as ex:
                return "UP read-err:%s" % str(ex)[:50]
        return "UP admin-FAIL"
    except Exception:
        return "DOWN"

print("pre-fire 18.1:", probe("192.168.18.1"))

n = Beacon2("192.168.18.1", "admin", PASS)
if not n.login():
    print("cannot login to 18.1 to fire deep factory; aborting"); sys.exit(0)

t0 = time.time()
try:
    r = n.s.post("https://192.168.18.1/restore_web_app.cgi?deep_factory",
                 data="csrf_token=%s&data=" % n.token, timeout=30)
    print("deep_factory resp: %s %s" % (r.status_code, r.text[:200]))
except Exception as ex:
    print("deep_factory POST err:", str(ex)[:120])

# classify: real wipe -> 18.1 goes DOWN for minutes. no-op -> still answers instantly.
time.sleep(12)
p = probe("192.168.18.1")
print("18.1 at +%ds:" % (time.time()-t0), p)
if "DOWN" in p:
    print("=> looks like a REAL wipe started (UI down). Launch background watcher for outcome + Beryl adoption.")
else:
    print("=> UI still answering instantly => deep factory NO-OPed under admin (likely operator/permission-gated).")

