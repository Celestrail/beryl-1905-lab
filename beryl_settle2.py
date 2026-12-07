"""Settle check after re-trigger: 193 UI state + Beryl adoption, now that 193 hangs behind 195."""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")
print("waiting 90s for 193 to re-apply...")
time.sleep(90)

# 193 UI on whichever address it's answering
found = False
for host in ["192.168.18.1", "192.168.8.193", "192.168.8.194"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            wm = None; ri = "?"
            try:
                wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            except Exception:
                pass
            try:
                ri = n.get("mesh_status_web_app.cgi").get("root_info")
            except Exception:
                pass
            print("193 UI @%s: workMode=%s root_info=%s" % (host, wm, ri))
            found = True
            break
    except Exception:
        pass
if not found:
    print("193 UI unreachable on 18.1/8.193/8.194")

# Beryl side
b = BerylSSH()
rc, out, err = b.run("ip -o -4 neigh | grep -i 'MAC_17'", timeout=15)
print("\n193 v4 on Beryl br-lan:", out.strip() or "(none — behind 195 now, may be NAT'd/bridged)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9'", timeout=25)
print("193 in Beryl conn_map:\n" + (out.strip() or "(bare/none)"))
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'", timeout=15)
print("i1905d agents:", out.strip() or "?")

# GL wpslist
try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("GL wpslist:")
    for e in r.get("result", {}).get("wpslist", []):
        print("  ", e.get("mac"), e.get("node_name"), e.get("status"))
except Exception as ex:
    print("GL err:", str(ex)[:100])
b.close()
print("DONE")


