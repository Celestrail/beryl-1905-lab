"""Watch HB710 NEW EasyMesh iface (:71 / .143) to full adoption under Beryl.
Success: AP_AUTOCONFIG issued to it, radios+VAPs under 'Jim' in conn_map, 3rd GL wpslist entry.
~5 min, stop on full adoption."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
for i in range(10):
    t0 = time.strftime("%H:%M:%S")
    rc, cm, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'e1:5d' | head -12", timeout=30)
    radios = len(re.findall(r"RADIO\[\d\]", cm)); jims = cm.count("Jim")
    rc, apc, err = b.run("grep -aE '22:e1:5d|20:e1:5d' /var/log/i1905d.log | grep -aE 'AP_AUTOCONFIGURATION|0x0008|0x0007' | tail -3", timeout=20)
    apc = "yes" if apc.strip() else "no"
    print("[%s] conn_map(radios=%d JimVAPs=%d) autoconfigIssued=%s" % (t0, radios, jims, apc))
    if radios and jims:
        print(">>> FULLY ADOPTED - radios under 'Jim'")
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
    print("\nGL wpslist:", wl, "| HB710 in list:", any("e1:5d" in m.lower() for m,_ in wl))
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

