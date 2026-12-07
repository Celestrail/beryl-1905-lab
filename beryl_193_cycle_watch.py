"""193 post-cycle watch: after user power-cycles 193, catch whether it emits a 1905
AP_AUTOCONFIGURATION_SEARCH (0x0007) like 195 does -> Beryl replies 0x0008 -> adopts.
Watch: any 193 (8f:a9 / 0b:00:1a) 1905 frame, a 0x0007 SEARCH from 193, 0x0008 to 193,
conn_map entry for 193, 3rd wpslist entry. 195 stays healthy as control. ~6 min."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, _ = b.run("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null", timeout=15)
print("new_join_confirmed:", out.strip())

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
    rc, out, _ = b.run("grep -a -iE '8f:a9|0b:00:1a' /var/log/i1905d.log | tail -5", timeout=20)
    frames193 = out.strip()
    n193 = b.run("grep -ac -iE '8f:a9|0b:00:1a' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip()
    search193 = b.run("grep -a -iE '8f:a9|0b:00:1a' /var/log/i1905d.log | grep -ac '0x0007' || echo 0", timeout=15)[1].strip()
    apc193 = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice '8f:a9\\|0b:00:1a' || echo 0", timeout=15)[1].strip()
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -iE '8f:a9|0b:00:1a' | head -6", timeout=30)
    cmt = cm.strip()
    wl = gl_wl()
    third = len(wl) > 2
    key = (n193, search193, apc193, bool(cmt), third)
    if key != prev:
        print("[%s] 193: i1905d_frames=%s search_0x0007=%s autoconfig_to_193=%s conn_map=%s wpslist_total=%d"
              % (t0, n193, search193, apc193, "Y" if cmt else "-", len(wl)))
        if frames193:
            print("   sample: " + frames193.replace("\n"," | ")[:260])
        prev = key
        if (int(apc193 or 0) > 0) or third or cmt:
            print("\n>>> 193 JOINED / ADOPTED")
            print("FINAL wpslist:", wl)
            break
    time.sleep(30)
b.close()
print("END wpslist:", gl_wl())
print("DONE")

