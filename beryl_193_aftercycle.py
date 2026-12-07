"""Post-cycle combined read: Beryl-side 193 1905 frames + 193's own UI workMode."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, _ = b.run("grep -a -iE '8f:a9|0b:00:1a' /var/log/i1905d.log | tail -8", timeout=20)
print("==== i1905d 193 frames ====")
print(out.strip() or "(ZERO 193 frames in current i1905d log)")
rc, out, _ = b.run("grep -ac -iE '8f:a9|0b:00:1a' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("193 frame count in log:", out.strip())
rc, out, _ = b.run("ip neigh | grep -i '8f:a9' || echo 'NO 193 NEIGH'", timeout=15)
print("193 neighbors:", out.strip())
b.close()
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    print("GL wpslist:", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
except Exception as ex:
    print("GL err:", str(ex)[:80])

from nokia_beacon2 import Beacon2
for host in ["192.168.18.1", "192.168.8.199", "192.168.8.193"]:
    try:
        n = Beacon2(host, "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__"))
        if not n.login():
            print("%s : UI up, login FAILED" % host); continue
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        st = n.get("mesh_status_web_app.cgi")
        print("%s : workMode=%s  rgw_serial=%s  root=%s"
              % (host, wm, st.get("is_rgwSerialNo"), st.get("root_info")))
        break
    except Exception as ex:
        print("%s : unreachable (%s)" % (host, str(ex)[:50]))
print("DONE")

