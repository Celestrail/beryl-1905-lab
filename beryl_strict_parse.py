"""Strict parse of conn_map: count RADIO/VAP lines only WITHIN the Device[3] (193) block,
not the preceding Device[2] (195) block. Plus i1905d two-way check + GL wpslist."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
for i in range(6):
    t0 = time.strftime("%H:%M:%S")
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
    lines = out.splitlines()
    # find Device[3] line index, block ends at next 'Device[' or EOF
    d3 = next((j for j, l in enumerate(lines) if "Device[3]" in l), None)
    if d3 is None:
        print("[%s] Device[3] NOT in conn_map at all" % t0)
    else:
        nxt = next((j for j in range(d3 + 1, len(lines)) if re.match(r"\s*Device\[\d\]", lines[j])), None)
        block = lines[d3:nxt if nxt else len(lines)]
        radios = sum(1 for l in block if re.search(r"RADIO\[\d\]", l))
        jims = sum(1 for l in block if "Jim" in l)
        clients = sum(1 for l in block if re.search(r"CLIENT\[\d\]", l))
        dev3mac = re.search(r"mac: ([0-9a-f:]+)", block[0]).group(1)
        print("[%s] Device[3] mac=%s radios=%d JimVAPs=%d clients=%d" % (t0, dev3mac, radios, jims, clients))
        if radios:
            print("--- 193 block ---")
            print("\n".join(block[:25]))
            break
    rc, out2, err = b.run("grep 'MAC_17' /var/log/i1905d.log | grep -c 'RX src'", timeout=15)
    rxcount = out2.strip()
    print("  i1905d RX-from-193 count:", rxcount, "(0 = one-way only, not adopted)")
    if not d3 or not radios:
        time.sleep(20)
b.close()

try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("\nGL wpslist:", [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")


