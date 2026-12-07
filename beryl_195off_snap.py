"""Post-'195 off' snapshot on Beryl: 195/193 neighbor state, conn_map, DHCP, i1905d activity,
GL wpslist. Settles: is 193 cabled in yet, is 195 cleanly down, is 193's autoconfig two-way."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, out, err = b.run("ip neigh | grep -iE 'ac:8f:a9|e0:1f:2b' || echo NONE", timeout=15)
print("==== neighbours (193 / 195) ====")
print(out.strip())

rc, out, err = b.run("logread -e 0 | grep -iE 'ac:8f:a9|e0:1f:2b' | grep -i dhcp | tail -8", timeout=20)
print("==== recent DHCP (193/195) ====")
print(out.strip() or "(none)")

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | head -30", timeout=30)
print("==== conn_map ====")
print(out.strip())

rc, out, err = b.run("tail -40 /var/log/i1905d.log | grep -E 'ac:8f:a9|e0:1f:2b' | tail -14", timeout=20)
print("==== i1905d recent (193/195) ====")
print(out.strip() or "(no recent lines - i1905d quiet about both)")
rc, out2, err = b.run("tail -3 /var/log/i1905d.log", timeout=15)
print("---- i1905d tail-3 (any) ----")
print(out2.strip() or "(log empty)")

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -E 'Agents connected|Onboarding'", timeout=25)
print("==== i1905d status ====")
print(out.strip() or "(none)")
b.close()

# GL wpslist
try:
    import gl_router as G, hashlib
    b2 = BerylSSH()
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("==== GL wpslist ====")
    print(" ", [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])])
    b2.close()
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

