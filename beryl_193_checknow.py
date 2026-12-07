"""After user manually set 193's mode: read 193 workMode + Beryl-side adoption state."""
import os, sys, json, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh(host):
    for _ in range(3):
        n = Beacon2(host, "admin", P)
        try:
            if n.login():
                return n
        except Exception:
            pass
        import time; time.sleep(3)
    return None

# 193 UI state
n = fresh("192.168.18.1")
if n:
    try:
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        ms = n.get("mesh_status_web_app.cgi")
        print("193 workMode:", wm)
        print("193 root_info:", json.dumps(ms.get("root_info"))[:200])
        print("193 is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo"))[:200])
        print("193 beacon_detail:", json.dumps(ms.get("beacon_detail"))[:200])
    except Exception as ex:
        print("193 UI read ERR:", str(ex)[:80])
else:
    print("193 UI unreachable at 192.168.18.1 (mgmt may be suppressed if now adopted/agent)")

# Beryl side
b = BerylSSH()
rc, out, _ = b.run("grep -a -iE 'ac:8f:a9|0b:00:1a' /var/log/i1905d.log | tail -10", timeout=20)
print("\n==== i1905d 193 frames ====")
print(out.strip() or "(still zero 193 1905 frames)")
rc, out, _ = b.run("grep -ac -iE 'ac:8f:a9|0b:00:1a' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("193 frame count:", out.strip())
rc, out, _ = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice 'ac:8f:a9\\|0b:00:1a' || echo 0", timeout=15)
print("autoconfig lines to 193:", out.strip())
rc, out, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -aciE 'ac:8f:a9|0b:00:1a' || echo 0", timeout=30)
print("193 conn_map lines:", out.strip())
b.close()
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    print("\nGL wpslist:", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")

