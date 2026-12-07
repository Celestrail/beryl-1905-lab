"""Ground truth after the WPS attempt + Beryl's 'next connection to take effect':
(1) Did Beryl's WPS engine log a PBC/press receipt? (i1905d/hostapd/logread wps|pbc|pair|press)
(2) Is HB710 (MAC_05) now sending AP_METRICS (0x000d) = AP up? count them.
(3) Fresh conn_map + GL wpslist after a 30s settle - did adoption advance?
(4) Does gl-mesh have a staged/pending HB710 entry? (node_add_status / onbd / pending agents)"""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

# 1) WPS / PBC receipt anywhere in Beryl logs
rc, out, err = b.run("logread -e 0 | grep -iE 'wps|pbc|pairing|pair |press|onboard' | tail -20", timeout=25)
print("==== WPS/PBC/onboard log lines (Beryl) ====")
print(out.strip() or "(no wps/pbc lines - WPS engine may not log here)")
rc, out, err = b.run("grep -iaE 'wps|pbc|pair' /var/log/i1905d.log | tail -10", timeout=15)
print("\n==== i1905d wps/pbc lines ====")
print(out.strip() or "(none in i1905d)")

# 2) AP_METRICS (0x000d) from HB710 = AP up
rc, out, err = b.run("grep -ac 'RX src: 22:e1:5d.*0x000d' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("\nHB710 AP_METRICS(0x000d RX) count:", out.strip())
rc, out, err = b.run("grep -ac 'AP_AUTOCONFIGURATION' /var/log/i1905d.log 2>/dev/null; grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -c 'e1:5d' || echo 0", timeout=15)
print("total AP_AUTOCONFIG lines / of-which to e1:5d:", out.strip())

time.sleep(30)
# 3) fresh conn_map + wpslist
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'e1:5d' | head -12", timeout=30)
cm = out.strip()
print("\n==== conn_map e1:5d after 30s settle ====")
print(cm or "(still not in conn_map)")
print("radios=%d JimVAPs=%d" % (len(re.findall(r'RADIO\[\d\]', cm)), cm.count("Jim")))

# 4) gl-mesh pending/staged agent view - use the RIGHT method
rc, out, err = b.run("ubus call gl-mesh get_wps_status 2>/dev/null | head -c 800", timeout=20)
print("\n==== gl-mesh get_wps_status ====")
print(out.strip() or "(empty)")
rc, out, err = b.run("ubus call gl-mesh get_node_add_status 2>/dev/null | head -c 400", timeout=20)
print("node_add_status:", (out.strip() or "(method may differ)"))
b.close()

try:
    import gl_router as G, hashlib, json
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    res = r.get("result",{})
    print("GL wpslist:", [(e.get("mac"),e.get("status")) for e in res.get("wpslist",[])])
    print("GL wps:", json.dumps(res.get("wps"))[:200], "| node_add_status:", res.get("node_add_status"))
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")


