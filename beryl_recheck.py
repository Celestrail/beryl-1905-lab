"""Re-check 193 adoption + discover GL gl-mesh methods. Small, fast."""
import sys, os, re, hashlib, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
import gl_router as G

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")

try:
    n = Beacon2("192.168.8.193", "admin", PASS)
    if n.login():
        st = n.get("mesh_status_web_app.cgi")
        print("193 root_info:", st.get("root_info"))
except Exception as ex:
    print("193 UI err:", str(ex)[:80])

b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A10 'MAC_17'", timeout=25)
print("=== conn_map Device[3] ===")
print(out.strip() or "(no block)")

# discover gl-mesh ubus methods (usage dump)
rc, out, err = b.run("ubus call gl-mesh 2>&1 | head -40", timeout=20)
print("=== gl-mesh methods ===")
print(out.strip() or "(none)")

rc, out, err = b.run("ubus call i1905d 2>&1 | head -30", timeout=20)
print("=== i1905d methods ===")
print(out.strip() or "(none)")
b.close()

try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    wl = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("=== GL wpslist ===")
    for e in (wl.get("result", {}).get("wpslist", [])):
        print("  ", e.get("mac"), e.get("node_name"), e.get("status"))
except Exception as ex:
    print("GL err:", str(ex)[:100])
print("DONE")


