"""8-min transition monitor: HB710 post-power-cycle -> Beryl adoption completion.
Tracks: (1) e1:5d neigh/dhcp return, (2) i1905d AP_AUTOCONFIG TX/RX to e1:5d,
(3) conn_map e1:5d block radios/Jim, (4) GL wpslist 3rd entry. Prints only on state change."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def gl_wps():
    try:
        import gl_router as G, hashlib
        G.login("root", os.environ.get("GLPW", "__GLPW__"))
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
        hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
        r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        return [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])]
    except Exception:
        return []

b = BerylSSH()
prev = None
done = False
for i in range(16):
    t0 = time.strftime("%H:%M:%S")
    rc, out, err = b.run("ip neigh | grep -iE '20:e1:5d' || echo NONE", timeout=15)
    neigh = "UP" if "NONE" not in out else "down"
    rc, out2, err = b.run("logread -e 0 | grep 'e1:5d' | grep -i dhcp | tail -1", timeout=15)
    dhcp = out2.strip().splitlines()[-1] if out2.strip() else ""
    # autoconfig activity
    rc, out3, err = b.run("grep -aE 'e1:5d' /var/log/i1905d.log | grep -aE 'AP_AUTOCONFIGURATION' | tail -4", timeout=20)
    apc = out3.strip()
    apc_tx = any("TX src: 94:83" in l for l in apc.splitlines())
    apc_rx = any("RX src:" in l for l in apc.splitlines())
    # conn_map
    rc, out4, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'e1:5d' | head -12", timeout=30)
    cm = out4.strip()
    radios = len(re.findall(r"RADIO\[\d\]", cm)); jims = cm.count("Jim")
    state = (neigh, bool(dhcp), apc_tx, apc_rx, radios, jims)
    if state != prev:
        print("[%s] neigh=%s dhcp=%s autoconfig(TX=%s RX=%s) conn_map radios=%d Jim=%d"
              % (t0, neigh, ("y" if dhcp else "-"), apc_tx, apc_rx, radios, jims))
        if dhcp:
            print("       dhcp:", dhcp[:110])
        if cm:
            print("       " + cm.replace("\n", " | ")[:280])
        prev = state
        if radios and jims:
            wl = gl_wps()
            hb_in = any("e1:5d" in m.lower() for m, _ in wl)
            print(">>> RADIOS SYNCED under 'Jim' | GL wpslist:", wl, "| HB710 in wpslist:", hb_in)
            done = True
            break
    time.sleep(30)
b.close()
if not done:
    wl = gl_wps()
    print("WINDOW END - not fully adopted. GL wpslist:", wl,
          "| HB710 in wpslist:", any("e1:5d" in m.lower() for m, _ in wl))
print("DONE")

