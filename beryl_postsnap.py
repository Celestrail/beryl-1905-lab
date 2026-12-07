"""Post-reset snapshot: 193 UI state (both addresses) + Beryl side. Read-only, bounded."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
state = {}
for host in ["192.168.18.1", "192.168.8.193"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if not n.login():
            state[host] = "UI UP, admin login FAILED"; continue
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        st = n.get("mesh_status_web_app.cgi")
        state[host] = dict(
            workMode=wm,
            root_info=st.get("root_info"),
            is_rgwSerialNo=st.get("is_rgwSerialNo"),
            beacons=st.get("beacon_detail"),
            entries=st.get("beaconEntries"),
        )
        break
    except Exception as ex:
        state[host] = "unreachable: " + str(ex)[:50]
print("==== 193 UI ====")
for k, v in state.items():
    print(" ", k, ":", v)

# Beryl side
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("ip neigh | grep -i ac:8f:a9", timeout=15)
print("\n==== 193 L2 on Beryl ===="); print(out.strip() or "(no neigh)")
rc, out, err = b.run("logread | grep -i 'ac:8f:a9' | grep -i dhcp | tail -4", timeout=15)
print("==== 193 DHCP (Beryl) ===="); print(out.strip() or "(none)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -B2 -A10 'ac:8f:a9'", timeout=25)
print("==== conn_map 193 ===="); print(out.strip() or "(absent)")
rc, out, err = b.run("tail -8 /var/log/i1905d.log", timeout=15)
print("==== i1905d tail ===="); print(out.strip())
b.close()

# GL wpslist
try:
    import gl_router as G, hashlib
    b2 = BerylSSH()
    rc, out, err = b2.run("echo ok", timeout=10)
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("==== GL wpslist ====")
    print(" ", [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])])
    b2.close()
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

