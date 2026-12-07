"""Catch HB710 adopting AFTER the staged config applies on its next connection.
Watch: e1:5d entering conn_map with RADIO[]/'Jim' VAPs, AP_AUTOCONFIGURATION to e1:5d
(no longer 0), and the 3rd GL wpslist entry. Early-exit on adoption. ~8 min."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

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

b = BerylSSH()
prev = None
for i in range(16):
    t0 = time.strftime("%H:%M:%S")
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'e1:5d' | head -12", timeout=30)
    cmt = cm.strip()
    radios = len(re.findall(r"RADIO\[\d\]", cmt)); jims = cmt.count("Jim")
    rc, ap, _ = b.run("grep -ac 'AP_AUTOCONFIGURATION' /var/log/i1905d.log 2>/dev/null; grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -c 'e1:5d' || echo 0", timeout=15)
    ap_lines = [l for l in ap.strip().splitlines() if l.strip().isdigit()]
    apc_to_hb = ap_lines[1] if len(ap_lines) > 1 else "0"
    wl = gl_wl()
    hb_in = any("e1:5d" in m.lower() for m,_ in wl)
    state = (cmt!="" , radios, jims, apc_to_hb, hb_in)
    if state != prev:
        print("[%s] conn_map_e15d=%s radios=%d JimVAPs=%d autoconfig_to_HB710=%s wpslist_HB710=%s (total %d)"
              % (t0, "Y" if cmt else "-", radios, jims, apc_to_hb, hb_in, len(wl)))
        if cmt:
            print("   " + cmt.replace("\n"," | ")[:240])
        prev = state
        if (radios and jims) or hb_in:
            print("\n>>> HB710 ADOPTED - radios under 'Jim' / wpslist entry present")
            print("FINAL wpslist:", wl)
            break
    time.sleep(30)
b.close()
wl = gl_wl()
print("END - HB710 in wpslist:", any("e1:5d" in m.lower() for m,_ in wl), "| wpslist:", wl)
print("DONE")

