"""Beryl-side watch for 193's 1905 auto-join: after user power-cycles 193, catch
193 emitting 0x0007 AP_AUTOCONFIGURATION_SEARCH, Beryl's 0x0008 response, 193 in
conn_map under Jim, and the 3rd wpslist entry. ~8 min, early-exit on adoption."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
PGL = os.environ.get("GLPW","__GLPW__")

def gl_wl():
    try:
        import gl_router as G, hashlib
        G.login("root", PGL)
        ch = G.rpc("challenge", {"username":"root"})["result"]
        crypt = G.sha256_crypt(PGL, ch["salt"])
        hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
        r = G.rpc("call",[sid,"mesh","get_wps_status",{}])
        return [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    except Exception:
        return []

# baseline
rc, out, _ = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | tail -3", timeout=15)
print("baseline 193 i1905d:", out.strip() or "(none yet)")

prev = None
for i in range(16):
    t0 = time.strftime("%H:%M:%S")
    f = b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    f = f[-1].strip() if f else "0"
    s = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    s = s[-1].strip() if s else "0"
    r = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0008' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    r = r[-1].strip() if r else "0"
    a = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice 'ac:8f:a9' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines()
    a = a[-1].strip() if a else "0"
    cm = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -ci 'ac:8f:a9' || echo 0", timeout=30)[1].strip().splitlines()
    cm = cm[-1].strip() if cm else "0"
    wl = gl_wl()
    third = len(wl) > 2
    key = (f,s,r,a,cm,third)
    if key != prev:
        print("[%s] 193: frames=%s search_07=%s resp_08=%s autoconf=%s conn_map=%s wps_total=%d" % (t0,f,s,r,a,cm,len(wl)))
        prev = key
        if int(cm or 0) > 0 or third:
            print("\n>>> 193 ADOPTED -> wpslist:", wl)
            rc,out,_ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9' | head -10", timeout=30)
            print(out.strip()[:300])
            break
    time.sleep(30)
b.close()
print("END wpslist:", gl_wl())
print("DONE")

