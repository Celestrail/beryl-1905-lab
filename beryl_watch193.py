"""5-min Beryl-side watch: 193 radios in conn_map / GL wpslist / lease. Prints on change only."""
import sys, os, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
import gl_router as G

PW = os.environ.get("GLPW", "__GLPW__")

def snap():
    b = BerylSSH()
    rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -1", timeout=15)
    lease = "lease" if "DHCPACK" in out else "renewing" if "DHCPREQUEST" in out else "none"
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9'", timeout=25)
    radioblock = out.strip() or "(bare)"
    nradios = radioblock.count("RADIO[")
    nclients = radioblock.count("CLIENT[")
    b.close()
    in_wl = "no"
    try:
        G.login("root", PW)
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(PW, ch["salt"])
        h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
        r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        wl = [e for e in r.get("result", {}).get("wpslist", []) if "ac8fa9" in e.get("mac", "").lower().replace(":", "")]
        in_wl = ("YES:" + wl[0].get("status", "?")) if wl else "no"
    except Exception:
        in_wl = "?"
    return "193: lease=%s radios=%d clients=%d inGL=%s" % (lease, nradios, nclients, in_wl)

print("T0:", snap())
last = None
t0 = time.time()
while time.time() - t0 < 300:
    time.sleep(30)
    s = snap()
    if s != last:
        print("[%s] %s" % (time.strftime("%H:%M:%S"), s))
        last = s
        if "radios=2" in s or "inGL=YES" in s:
            print("ADOPTION COMPLETE")
            break
print("WATCH DONE")

