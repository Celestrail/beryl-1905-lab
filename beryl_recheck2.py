"""Re-check 193 post-reboot state: UI (.18.1 / .8.193), mesh_status, and Beryl's adoption views."""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")

ui = None
for host in ["192.168.18.1", "192.168.8.193"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            ui = (host, n)
            break
    except Exception:
        pass

if ui:
    host, n = ui
    print("193 UI @%s" % host)
    try:
        print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    except Exception as ex:
        print("workMode ERR:", str(ex)[:60])
    try:
        st = n.get("mesh_status_web_app.cgi")
        print("root_info:", st.get("root_info"))
        print("beacon_detail:", st.get("beacon_detail"))
        print("beaconEntries:", st.get("beaconEntries"))
    except Exception as ex:
        print("mesh_status ERR:", str(ex)[:80])
else:
    print("193 UI still down on .18.1 and .8.193 (boot not done, or backhaul path broken?)")

b = BerylSSH()
rc, out, err = b.run("ip -o -4 neigh | grep -i 'MAC_17'", timeout=15)
print("\n193 on Beryl br-lan:", out.strip() or "(gone - backhaul through 195 not bridging yet?)")
rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -3", timeout=15)
print("193 dhcp:", out.strip() or "(none)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9'", timeout=25)
print("193 conn_map block:\n" + (out.strip() or "(bare)"))
b.close()

try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("\nGL wpslist:")
    for e in r.get("result", {}).get("wpslist", []):
        print("  ", e.get("mac"), e.get("node_name"), e.get("status"))
except Exception as ex:
    print("GL err:", str(ex)[:100])
print("DONE")


