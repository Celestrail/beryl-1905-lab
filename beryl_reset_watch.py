"""~10min transition monitor for user's physical reset of 193 (Beryl cable stays in).
Polls every 30s: 193 UI (18.1) workMode+root_info, Beryl lease, conn_map radios, GL wpslist.
Prints only on state change. Success = radios>0 OR 193 in GL wpslist.
"""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")

def in_wl_yes(bb):
    return "inGL=YES" in bb

def ui_state():
    try:
        n = Beacon2("192.168.18.1", "admin", PASS)
        if not n.login():
            return "18.1 up/adminFAIL"
        try:
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        except Exception:
            wm = "?"
        try:
            ri = n.get("mesh_status_web_app.cgi").get("root_info")
            ri = str(ri)
        except Exception:
            ri = "?"
        return "18.1 UP mode=%s root=%s" % (wm, ri)
    except Exception:
        return "18.1 down"

def beryl_state():
    b = BerylSSH()
    rc, out, err = b.run("ip -o -4 neigh | grep -i 'MAC_17' | head -1", timeout=15)
    lease = "lease" if ("REACHABLE" in out or "STALE" in out) else "no-lease"
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A3 'ac:8f:a9' | grep -c 'RADIO'", timeout=25)
    radios = out.strip() or "0"
    b.close()
    in_wl = "no"
    try:
        G.login("root", PW)
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(PW, ch["salt"])
        h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
        r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        for e in r.get("result", {}).get("wpslist", []):
            if "ac8fa9" in e.get("mac", "").lower().replace(":", ""):
                in_wl = "YES"
    except Exception:
        in_wl = "?"
    return "lease=%s radios=%s inGL=%s" % (lease, radios, in_wl)

print("BASELINE [%s]:" % time.strftime("%H:%M:%S"), ui_state(), "|", beryl_state())

last = None
t0 = time.time()
while time.time() - t0 < 600:
    time.sleep(30)
    u = ui_state()
    bb = beryl_state()
    st = "%s | %s" % (u, bb)
    if st != last:
        print("[%s] %s" % (time.strftime("%H:%M:%S"), st))
        last = st
        radios = bb.split("radios=")[1].split()[0] if "radios=" in bb else "0"
        if in_wl_yes(bb) or (radios.isdigit() and int(radios) > 0):
            print("SUCCESS: 193 radios synced or in GL wpslist")
            break
print("MONITOR DONE")


