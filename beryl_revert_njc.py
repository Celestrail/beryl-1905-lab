"""Revert the new_join_confirmed flip that likely broke new-node adoption:
 - read current gl-mesh new_join_confirmed (expect 1, my earlier flip)
 - back up gl-mesh, set new_join_confirmed=0 (stock auto-confirm), commit, restart gl-mesh
 - 6-min watch: HB710 (e1:5d) adopted = conn_map entry + autoconfig to e1:5d >0 + JimVAPs + wpslist 3rd
 - if it lands, HB710 is done; if not, the flag was NOT the cause and we stop."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, cur, err = b.run("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null", timeout=15)
print("gl-mesh new_join_confirmed BEFORE:", cur.strip())
if cur.strip() == "0":
    print("Already 0 - not my flip's cause. Reverting nothing; just watch.")
else:
    rc, out, err = b.run("cp /etc/config/gl-mesh /etc/config/gl-mesh.bak.njc.$(date +%s) && "
                          "uci set gl-mesh.@base[0].new_join_confirmed=0 && "
                          "uci commit gl-mesh && /etc/init.d/gl-mesh restart && echo flipped-to-0", timeout=40)
    print("revert+restart:", out.strip() or "(done)")
    rc, cur, err = b.run("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null", timeout=15)
    print("gl-mesh new_join_confirmed AFTER:", cur.strip())

# let gl-mesh + i1905d settle
time.sleep(20)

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

print("\n=== watching HB710 adoption (6 min, gl-mesh just restarted) ===")
prev = None
for i in range(12):
    t0 = time.strftime("%H:%M:%S")
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'e1:5d' | head -12", timeout=30)
    cmt = cm.strip()
    radios = len(re.findall(r"RADIO\[\d\]", cmt)); jims = cmt.count("Jim")
    rc, ap, _ = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -c 'e1:5d' || echo 0", timeout=15)
    apc = ap.strip()
    wl = gl_wl()
    hb = any("e1:5d" in m.lower() for m,_ in wl)
    key = (radios, jims, apc, hb)
    if key != prev:
        print("[%s] e1:5d conn_map(radios=%d Jim=%d) autoconfig_to_HB=%s in_wpslist=%s"
              % (t0, radios, jims, apc, hb))
        prev = key
        if (radios and jims) or hb:
            print("\n>>> HB710 ADOPTED after new_join_confirmed revert")
            print("FINAL wpslist:", wl)
            break
    time.sleep(30)
b.close()
wl = gl_wl()
print("END - HB710 in wpslist:", any("e1:5d" in m.lower() for m,_ in wl), "| wpslist:", wl)
print("DONE")

