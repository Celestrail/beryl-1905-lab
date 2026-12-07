"""Snapshot for the 193-out / HB710-in swap:
 - 193 (:61/:65) neighbor state (expect gone/stale)
 - HB710 MAC MAC_04 anywhere (neigh, dhcp, i1905d)
 - new 1905 MACs on Beryl since 20:10 (any fresh agent announcing itself)
 - conn_map device list + i1905d agents + GL wpslist"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

HB = "MAC_04"
b = BerylSSH()
rc, out, err = b.run("ip neigh | grep -iE 'ac:8f:a9|20:e1:5d' || echo NONE", timeout=15)
print("==== neighbours (193 / HB710) ===="); print(out.strip())
rc, out, err = b.run("logread -e 0 | grep -iE 'ac:8f:a9|20:e1:5d' | grep -i dhcp | tail -6", timeout=20)
print("==== recent DHCP ===="); print(out.strip() or "(none)")
rc, out, err = b.run("tail -60 /var/log/i1905d.log | grep -oE '(src|dst): [0-9a-f]{2}(?::[0-9a-f]{2}){5}' | awk -F' ' '{print $2}' | sort | uniq -c | sort -rn | head -8", timeout=20)
print("==== i1905d peers (last 60 lines, by MAC) ===="); print(out.strip() or "(no 1905 traffic)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E '^\\s*Device\\[' ", timeout=30)
print("==== conn_map devices ===="); print(out.strip() or "(none)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\":[^,}]*'", timeout=25)
print("==== i1905d agents ===="); print(out.strip() or "(none)")
b.close()

try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("==== GL wpslist ====")
    print(" ", [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")


