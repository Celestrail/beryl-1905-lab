"""5-min adoption watch: 193's i1905d entry is :61 (its 1905 identity), L2/DHCP is :65/.199.
Watch for: :61 block in conn_map gaining RADIOs/VAPs on 'Jim', i1905d two-way (RX from :61),
GL wpslist 3rd entry. Also print 193's own SSID(s) from the pre-reset backup (what green 193
serves if NOT Beryl-managed)."""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

# 193's own SSID from pre-reset backup (what its radios serve in AP mode)
bk = os.path.join(os.getcwd(), "out", "beryl_onbd", "193_pre_reset_backup.json")
ssids = []
if os.path.exists(bk):
    t = open(bk, encoding="utf-8", errors="replace").read()
    ssids = sorted(set(re.findall(r'"ssidName"\s*:\s*"([^"]*)"', t)))
print("193's own SSIDs (from pre-reset backup):", ssids or "(none found)")

b = BerylSSH()
for i in range(10):
    t0 = time.strftime("%H:%M:%S")
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -B2 -A14 'MAC_17'", timeout=30)
    block = out.strip()
    radios = len(re.findall(r"RADIO\[\d\]", block))
    jims = len(re.findall(r"Jim", block))
    rc, out2, err = b.run("grep 'MAC_17' /var/log/i1905d.log | grep 'RX src' | tail -2", timeout=15)
    rx = out2.strip()
    twoway = "RX src: MAC_17" in rx
    print("[%s] :61 block radios=%d JimVAPs=%d twoWay1905=%s" % (t0, radios, jims, twoway))
    if radios > 0:
        print("\n*** RADIOS ON :61 - ADOPTION IN PROGRESS ***")
        print(block[:1500])
        break
    time.sleep(30)

b.close()

# GL wpslist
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


