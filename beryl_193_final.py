"""193 final join watch: catch 1905 search from 193, Beryl autoconfig to it, conn_map, wpslist 3rd.
Also reads 193's workMode now (should be != RGW). ~8 min, early-exit on adoption."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
b = BerylSSH()

# 193 current workMode (try both its Beryl lease and old address)
for h in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(h, "admin", P)
        if n.login():
            print("193 workMode (%s):" % h, n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            break
    except Exception:
        continue

def gl_wl():
    try:
        import gl_router as G, hashlib
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge", {"username":"root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
        r = G.rpc("call",[sid,"mesh","get_wps_status",{}])
        return [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    except Exception:
        return []

prev = None
for i in range(16):
    t0 = time.strftime("%H:%M:%S")
    f = b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    f = f[-1].strip() if f else "0"
    s = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    s = s[-1].strip() if s else "0"
    a = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice 'ac:8f:a9' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    a = a[-1].strip() if a else "0"
    cm = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -ci 'ac:8f:a9' || echo 0", timeout=30)[1].strip().splitlines()
    cm = cm[-1].strip() if cm else "0"
    wl = gl_wl()
    third = len(wl) > 2
    key = (f,s,a,cm,third)
    if key != prev:
        print("[%s] 193: frames=%s search=%s autoconfig=%s conn_map=%s wps_total=%d" % (t0,f,s,a,cm,len(wl)))
        prev = key
        if int(cm or 0)>0 or int(a or 0)>0 or third:
            print("\n>>> 193 ADOPTING -> wpslist:", wl)
            rc,out,_ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9' | head -10", timeout=30)
            print(out.strip()[:400])
            break
    time.sleep(30)
b.close()
print("END wpslist:", gl_wl())
print("DONE")

