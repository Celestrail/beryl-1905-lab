"""193 post-cycle watch (bug-fixed): boot-state + 6-min adoption watch.
193 is expected to boot back into RGW self-ROOT (mode persists). Watch catches ANY
1905 activity / AP_AUTOCONFIGURATION_SEARCH / conn_map / wpslist 3rd entry anyway."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, _ = b.run("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null", timeout=15)
print("new_join_confirmed:", out.strip())
rc, out, _ = b.run("ip neigh | grep -ic '8f:a9' || echo 0", timeout=15)
print("193 neigh count:", out.strip())

from nokia_beacon2 import Beacon2
def wm_check():
    for host in ["192.168.18.1", "192.168.8.199"]:
        try:
            n = Beacon2(host, "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__"))
            if not n.login():
                continue
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            print("193 UI workMode (%s): %s" % (host, wm))
            return wm
        except Exception:
            continue
    print("193 UI unreachable on .18.1/.199 (still booting or mgmt suppressed)")

time.sleep(20)
wm_check()

def gl_wl():
    try:
        import gl_router as G, hashlib
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge", {"username":"root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
        r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
        return [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    except Exception:
        return []

prev = None
for i in range(12):
    t0 = time.strftime("%H:%M:%S")
    f193 = b.run("grep -ac -iE 'ac:8f:a9|0b:00:1a' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    f193 = f193[-1].strip() if f193 else "0"
    s193 = b.run("grep -a -iE 'ac:8f:a9|0b:00:1a' /var/log/i1905d.log | grep -ac '0x0007' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    s193 = s193[-1].strip() if s193 else "0"
    a193 = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice 'ac:8f:a9\\|0b:00:1a' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    a193 = a193[-1].strip() if a193 else "0"
    cm = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -aciE 'ac:8f:a9|0b:00:1a' || echo 0", timeout=30)[1].strip().splitlines()
    cm = cm[-1].strip() if cm else "0"
    wl = gl_wl()
    third = len(wl) > 2
    key = (f193, s193, a193, cm, third)
    if key != prev:
        print("[%s] 193: 1905frames=%s search_0x0007=%s autoconfig_to_193=%s conn_map_lines=%s wpslist_total=%d"
              % (t0, f193, s193, a193, cm, len(wl)))
        prev = key
        if int(cm or 0) > 0 or int(a193 or 0) > 0 or third:
            print("\n>>> 193 JOINING/ADOPTING - wpslist:", wl)
            break
    time.sleep(30)
b.close()
print("END wpslist:", gl_wl())
print("DONE")

