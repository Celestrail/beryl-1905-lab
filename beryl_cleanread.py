"""One clean read: 193 root_info via its .193 UI + GL wpslist + conn_map Device[3] JSON.
Tells us if 193 is actually close or still stuck as self-root."""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")

# 193's own view via Beryl-LAN IP
try:
    n = Beacon2("192.168.8.193", "admin", PASS)
    if n.login():
        print("193 workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        st = n.get("mesh_status_web_app.cgi")
        print("193 root_info:", st.get("root_info"))
        print("193 beacons:", st.get("beacon_detail") or st.get("beaconEntries"))
    else:
        print("193 UI up but admin login FAILED (post-reboot creds?)")
except Exception as ex:
    print("193 UI unreachable:", str(ex)[:80])

# Beryl-side
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map -o json 2>/dev/null", timeout=25)
try:
    cm = json.loads(out)
    for d in cm:
        mac = d.get("mac", "")
        if "ac8fa9" in mac.replace(":", "") or "e01f2b" in mac.replace(":", ""):
            print("\nconn_map device:", mac, "name=", d.get("name"), "radios=", len(d.get("radios", [])))
except Exception:
    print("\nconn_map raw:", out[:300])
b.close()

# GL wpslist
try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    wl = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("\nGL wpslist:")
    for e in (wl.get("result", {}).get("wpslist", [])):
        print("  ", e.get("mac"), e.get("node_name"), "status=", e.get("status"))
except Exception as ex:
    print("GL err:", str(ex)[:100])
print("DONE")

