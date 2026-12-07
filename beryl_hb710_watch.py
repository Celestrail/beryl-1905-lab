"""HB710-in monitor: catch MAC_04 on Beryl (dhcp/neighbor/i1905d/conn_map/wpslist)
over ~10 minutes. Success = adopted agent (radios under Jim + wpslist 3rd entry).
Also flags the negative case: if it shows as a plain client (dhcp only, no 1905), it's not
an i1905/EasyMesh node."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
HB = "MAC_04"
b = BerylSSH()
seen = {}
for i in range(20):
    t0 = time.strftime("%H:%M:%S")
    rc, out, err = b.run("ip neigh | grep -i 20:e1:5d || echo NONE", timeout=15)
    nb = "YES" if "NONE" not in out else "no"
    rc, out2, err = b.run("logread -e 0 | grep '20:e1:5d' | grep -i dhcp | tail -2", timeout=20)
    dhcp = out2.strip().splitlines()[-1] if out2.strip() else ""
    rc, out3, err = b.run("grep -c '20:e1:5d' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
    i1905_hits = out3.strip()
    rc, out4, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 '20:e1:5d'", timeout=30)
    cblock = out4.strip()
    jims = cblock.count("Jim") if cblock else 0
    key = (nb, bool(dhcp), i1905_hits, jims)
    if key != seen.get(t0):
        print("[%s] neigh=%s dhcp=%s i1905log_lines=%s conn_map_JimVAPs=%d"
              % (t0, nb, ("yes: " + dhcp[:80]) if dhcp else "no", i1905_hits, jims))
        seen[t0] = key
        if cblock:
            print("   " + cblock.replace("\n", " | ")[:300])
    time.sleep(30)
b.close()

# final GL wpslist
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("\nFINAL GL wpslist:", [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")


