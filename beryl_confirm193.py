"""Confirm 193 demoted: read 8.193 workMode + Beryl topology type detail for 193 MAC."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
import gl_router as G

MAC193 = "MAC_17"

print("=== 193 @ 192.168.8.193 (post-demotion) ===")
for pw in ("__NOKIA_UI_PASS__", "__PSK_CANDIDATE__"):
    n = Beacon2("192.168.8.193", "admin", pw)
    if n.login():
        try: print("workMode:", n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode"))
        except Exception as e: print("workMode ERR", str(e)[:80])
        try:
            ms = n.get("mesh_status_web_app.cgi")
            print("is_rgwSerialNo:", [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])])
            print("root_info:", json.dumps(ms.get("root_info"))[:200])
            bd = ms.get("beacon_detail") or []
            print("beacon_detail:", json.dumps(bd)[:300])
        except Exception as e: print("mesh_status ERR", str(e)[:80])
        break
else:
    print("193 @ 8.193 login failed with both creds")

print("\n=== Beryl topology: 193 entry detail (type=1 is a mesh NODE) ===")
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    topo = q("mesh", "get_topology")
    cl = topo.get("clients", []) if isinstance(topo, dict) else []
    for c in cl:
        if (c.get("mac") or "").lower() == MAC193:
            print("193 in topology:", json.dumps(c))
    if not any((c.get("mac") or "").lower() == MAC193 for c in cl):
        print("193 NOT in topology now")
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    found_wps = [w for w in wps if (w.get("mac") or "").lower() == MAC193]
    print("193 in wpslist:", json.dumps(found_wps) if found_wps else "still NONE")
except Exception as e:
    print("beryl rpc err:", str(e)[:120])
print("\nDONE")



