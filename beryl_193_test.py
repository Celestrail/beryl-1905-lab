"""193-back test under new_join_confirmed=0:
STEP 1 (immediate): is 193 present? neigh/dhcp/i1905d RX from ac:8f:a9 + 0b:00:1a.
STEP 2 (6-min watch): adoption = e1:5d-style signals for 193: conn_map entry with ac:8f:a9/0b:00:1a,
AP_AUTOCONFIGURATION issued TO 193, 3rd GL wpslist entry. Early-exit on adoption."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null", timeout=15)
print("new_join_confirmed:", out.strip())
rc, out, err = b.run("ip neigh | grep -iE '8f:a9' || echo 'NO 193 NEIGH'", timeout=15)
print("193 neighbors:", out.strip())
rc, out, err = b.run("logread -e 0 | grep -iE '8f:a9' | grep -i dhcp | tail -4", timeout=20)
print("193 dhcp:", out.strip() or "(none)")
rc, out, err = b.run("tail -40 /var/log/i1905d.log | grep -aiE '8f:a9|0b:00:1a' | tail -8", timeout=20)
print("i1905d 193 activity:", out.strip() or "(none in last 40 lines)")
rc, out, err = b.run("grep -ac 'AP_AUTOCONFIGURATION' /var/log/i1905d.log; grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice '8f:a9\\|0b:00:1a' || echo 0", timeout=15)
print("autoconfig total / to-193:", out.strip().replace("\n"," "))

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

prev = None
for i in range(12):
    t0 = time.strftime("%H:%M:%S")
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 -iE '8f:a9|0b:00:1a' | head -12", timeout=30)
    cmt = cm.strip()
    radios = len(re.findall(r"RADIO\[\d\]", cmt)); jims = cmt.count("Jim")
    rc, ap, _ = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice '8f:a9\\|0b:00:1a' || echo 0", timeout=15)
    apc = ap.strip()
    wl = gl_wl()
    third = len(wl) > 2
    key = (radios, jims, apc, third)
    if key != prev:
        print("[%s] 193 conn_map(radios=%d Jim=%d) autoconfig_to_193=%s wpslist_total=%d"
              % (t0, radios, jims, apc, len(wl)))
        if cmt:
            print("   " + cmt.replace("\n"," | ")[:240])
        prev = key
        if (radios and jims) or third:
            print("\n>>> 193 ADOPTED under new_join_confirmed=0")
            print("FINAL wpslist:", wl)
            break
    time.sleep(30)
b.close()
wl = gl_wl()
print("END wpslist:", wl)
print("DONE")

