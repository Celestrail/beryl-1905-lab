"""Post-spoof ground-truth: (1) Beryl-side 193 radios/GL, (2) 193 UI self-state if back, (3) 195 health.
Decisive checkpoint to decide: keep spoofing vs re-point 193 BSGS root vs accept block."""
import sys, os, json, hashlib, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
import gl_router as G

PASS = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW","__GLPW__")

b = BerylSSH()
rc,out,err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A9 'ac:8f:a9' | head -12", timeout=25)
print("=== Beryl: 193 block ===")
print(out.strip() or "(bare - no radios)")
rc,out,err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/e0:1f:2b/{f=1} f&&/CLIENT\\[/{c++} f&&/Device\\[3/{exit} END{print c+0\" clients under 195\"}'", timeout=25)
print("195 clients:", out.strip())
rc,out,err = b.run("grep -c 'AP_AUTOCONFIGURATION_RESPONSE.*ac:8f:a9' /var/log/i1905d.log", timeout=15)
print("total Beryl->193 autoconfig pushes:", out.strip())
b.close()

# GL wpslist
try:
    G.login("root", PW)
    ch=G.rpc("challenge",{"username":"root"})["result"]; crypt=G.sha256_crypt(PW,ch["salt"])
    h=hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid=G.rpc("login",{"username":"root","hash":h})["result"]["sid"]
    r=G.rpc("call",[sid,"mesh","get_wps_status",{}])
    print("\nGL wpslist:", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
except Exception as ex:
    print("GL err:", str(ex)[:80])

# 193 UI
print("\n=== 193 UI self-state ===")
ui=False
for host in ["192.168.18.1","192.168.8.193"]:
    try:
        n=Beacon2(host,"admin",PASS)
        if n.login():
            wm=n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            st=n.get("mesh_status_web_app.cgi")
            print("%s workMode=%s root_info=%s beacons=%s" % (host, wm, st.get("root_info"), st.get("beacon_detail")))
            ui=True; break
    except Exception:
        pass
if not ui:
    print("193 UI dark on .18.1/.8.193")
print("DONE")

