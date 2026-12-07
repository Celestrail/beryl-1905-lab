"""Watch HB710 return from its EasyMesh-agent reboot: catch DHCP re-lease, 1905 RX reappearing,
conn_map Device line + radios/Jim, GL wpslist. ~6 min."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
for i in range(12):
    t0 = time.strftime("%H:%M:%S")
    rc, out, err = b.run("ip neigh | grep -i 20:e1:5d || echo NONE", timeout=15)
    nb = "UP" if "NONE" not in out else "down"
    rc, out2, err = b.run("logread -e 0 | grep '20:e1:5d' | grep -i dhcp | tail -1", timeout=15)
    dhcp = out2.strip().splitlines()[-1] if out2.strip() else ""
    rc, out3, err = b.run("grep -c 'RX src: 22:e1:5d' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
    rx = out3.strip().splitlines()[-1]
    rc, out4, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A4 'e1:5d' | head -8", timeout=30)
    cm = out4.strip()
    radios = len(re.findall(r"RADIO\[\d\]", cm)); jims = cm.count("Jim")
    print("[%s] neigh=%s dhcp=%s i1905_RXtotal=%s conn_map(radios=%d Jim=%d) %s"
          % (t0, nb, ("y" if dhcp else "-"), rx, radios, jims, cm.replace("\n", " | ")[:160] if cm else ""))
    if radios and jims:
        print(">>> FULLY ADOPTED")
        break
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
    print("\nGL wpslist:", wl, "| HB710 present:", any("e1:5d" in m.lower() for m,_ in wl))
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

