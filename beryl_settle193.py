"""Settle-check: did 193's 1905 enrollment complete? (radios in conn_map, root_info flip, GL wpslist)"""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
import gl_router as G

time.sleep(120)  # settle
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")

# 193's own view (now on Beryl LAN)
try:
    n = Beacon2("192.168.8.193", "admin", PASS)
    if n.login():
        print("193 workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        st = n.get("mesh_status_web_app.cgi")
        print("193 root_info:", st.get("root_info"))
        print("193 beacons:", st.get("beacon_detail") or st.get("beaconEntries"))
    else:
        print("193 UI up but admin login FAILED")
except Exception as ex:
    print("193 UI unreachable:", str(ex)[:80])

print()
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'MAC_17'", timeout=25)
print("=== conn_map 193 (full) ===")
print(out.strip() or "(no 193 block)")

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'", timeout=15)
print("i1905d agents:", out.strip())
b.close()

# GL wpslist
try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    wl = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("\n=== GL wpslist ===")
    for e in (wl.get("result", {}).get("wpslist", [])):
        print("  ", e.get("mac"), e.get("node_name"), "status=", e.get("status"))
except Exception as ex:
    print("GL err:", str(ex)[:100])
print("DONE")


