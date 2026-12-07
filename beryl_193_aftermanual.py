"""193 post-manual-switch watch: find its new lease (mac ac:8f:a9 / :61/:65), read its
UI workMode at the new IP if reachable, and watch Beryl for 193's AP_AUTOCONFIGURATION_SEARCH
/ autoconfig / conn_map / wpslist 3rd entry. ~6 min."""
import os, sys, json, re, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
b = BerylSSH()

rc, out, _ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' || echo NONE", timeout=20)
print("193 current Beryl lease:", out.strip() or "(no 193 lease on Beryl - it may be on its own net still)")
rc, out, _ = b.run("ip neigh | grep -i '8f:a9' || echo NO-NEIGH", timeout=15)
print("193 neigh:", out.strip())
rc, out, _ = b.run("head -1 /var/log/i1905d.log", timeout=15)
print("i1905d log start:", out.strip())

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

# try UI at any 193 lease IP found
leaseip = re.findall(r"192\.168\.\d+\.\d+", out) if "192.168" in out else []
hosts = list(dict.fromkeys(["192.168.8.199"] + leaseip + ["192.168.18.1"]))
for h in hosts:
    try:
        n = Beacon2(h, "admin", P)
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            print("193 UI at %s : workMode=**%s** root=%s rgw=%s" % (
                h, wm,
                json.dumps(ms.get("root_info"))[:120],
                json.dumps(ms.get("is_rgwSerialNo"))[:120]))
            break
    except Exception:
        continue
else:
    print("193 UI unreachable everywhere - may still be booting, or mgmt suppressed")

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
        print("[%s] 193: 1905frames=%s search_0x0007=%s autoconfig_to_193=%s conn_map=%s wpslist_total=%d"
              % (t0, f193, s193, a193, cm, len(wl)))
        prev = key
        if int(cm or 0) > 0 or int(a193 or 0) > 0 or third:
            print("\n>>> 193 JOINING/ADOPTING - wpslist:", wl)
            break
    time.sleep(30)
b.close()
print("END wpslist:", gl_wl())
print("DONE")

