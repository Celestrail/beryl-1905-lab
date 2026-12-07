"""Watch HB710 (22:e1:5d 1905 side / 20:e1:5d dhcp side) to FULL adoption:
 conn_map Device block gains RADIO[]/Jim VAPs + GL wpslist 3rd entry + i1905d two-way continues."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
for i in range(10):
    t0 = time.strftime("%H:%M:%S")
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
    lines = out.splitlines()
    idx = next((j for j,l in enumerate(lines) if "e1:5d" in l and "Device[" in l), None)
    if idx is None:
        print("[%s] HB710 not in conn_map yet" % t0)
        radios = jims = 0
    else:
        nxt = next((j for j in range(idx+1,len(lines)) if re.match(r"\s*Device\[\d\]", lines[j])), None)
        block = lines[idx:nxt if nxt else len(lines)]
        radios = sum(1 for l in block if re.search(r"RADIO\[\d\]", l))
        jims = sum(1 for l in block if "Jim" in l)
        print("[%s] HB710 in conn_map: radios=%d JimVAPs=%d" % (t0, radios, jims))
        if radios and jims:
            print(">>> FULLY ADOPTED - radios synced under 'Jim'")
            print("\n".join(block[:20]))
            break
    rc, out2, err = b.run("grep -c 'RX src: 22:e1:5d' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
    print("   i1905d two-way RX count:", out2.strip())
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
    wl = [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    print("\nFINAL GL wpslist:", wl)
    print("HB710 in wpslist:", any("e1:5d" in m.lower() for m,_ in wl))
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

