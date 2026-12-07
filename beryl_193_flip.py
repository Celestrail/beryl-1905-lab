"""Switch 193 from RGW (root) to AP (agent) via whw_beacon_mode_app_web_app.cgi,
try candidate param names, verify workMode flipped, then watch Beryl adopt it.
Fresh session per call (UI is flaky). Only attempt one mutating call at a time."""
import os, sys, json, time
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

def workmode():
    n = fresh()
    if not n: return "UNREACHABLE"
    try:
        return n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    except Exception as ex:
        return "ERR:"+str(ex)[:40]

print("workMode now:", workmode())
cur = workmode()
if cur not in ("RGW","ROOT"):
    print("unexpected mode %r - aborting to avoid clobbering state" % cur)
    sys.exit(0)

# candidate switch calls (GET with query first - matches their status CGI style)
cands = [
    ("GET  ?setWorkMode=AP",  lambda m: m.s.post(m.base + "/whw_beacon_mode_app_web_app.cgi?setWorkMode=AP", data="csrf_token=%s"%m.token, timeout=20)),
    ("POST form workMode=AP", lambda m: m.s.post(m.base + "/whw_beacon_mode_app_web_app.cgi", data="csrf_token=%s&workMode=AP"%m.token, timeout=20)),
    ("GET  ?workMode=AP",     lambda m: m.s.post(m.base + "/whw_beacon_mode_app_web_app.cgi?workMode=AP", data="csrf_token=%s"%m.token, timeout=20)),
    ("GET  ?setWorkMode",     lambda m: m.s.post(m.base + "/whw_beacon_mode_app_web_app.cgi?setWorkMode", data="csrf_token=%s"%m.token, timeout=20)),
]
flipped = False
for name, call in cands:
    m = fresh()
    if not m:
        print(name, "-> no session"); continue
    try:
        r = call(m)
        body = r.text.strip()[:300]
        print("TRY %s -> HTTP %d : %s" % (name, r.status_code, body))
    except Exception as ex:
        print("TRY %s -> ERR %s" % (name, str(ex)[:60]))
        continue
    time.sleep(5)
    wm = workmode()
    print("  workMode after:", wm)
    if wm in ("AP","AGENT","BSS") or wm not in ("RGW","ROOT"):
        print("  ** FLIPPED **")
        flipped = True
        break
    if '"result":0' in body or '"result": 0' in body:
        # reported success but mode unchanged - maybe takes time or wrong param
        time.sleep(10); wm2 = workmode()
        print("  recheck:", wm2)
        if wm2 not in ("RGW","ROOT"):
            flipped = True; break

if not flipped:
    print("\nNo candidate flipped the mode. Last workMode:", workmode())
    print("UI may need the manual toggle (192.168.18.1, admin), or operator lock is refusing.")
    sys.exit(0)

print("\n=== watching Beryl for 193 adoption (6 min) ===")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
prev = None
for i in range(12):
    t0 = time.strftime("%H:%M:%S")
    f193 = b.run("grep -ac -iE '8f:a9|0b:00:1a' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip()
    s193 = b.run("grep -a -iE '8f:a9|0b:00:1a' /var/log/i1905d.log | grep -ac '0x0007' || echo 0", timeout=15)[1].strip()
    a193 = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice '8f:a9\\|0b:00:1a' || echo 0", timeout=15)[1].strip()
    cm = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -ciE '8f:a9|0b:00:1a' || echo 0", timeout=30)[1].strip()
    key = (f193, s193, a193, cm)
    if key != prev:
        print("[%s] 193: 1905frames=%s search=%s autoconfig=%s conn_map_lines=%s" % (t0, *key))
        prev = key
        if int(cm or 0) > 0 or int(a193 or 0) > 0:
            print(">>> 193 ADOPTING")
            break
    time.sleep(30)
b.close()
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    print("GL wpslist:", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

