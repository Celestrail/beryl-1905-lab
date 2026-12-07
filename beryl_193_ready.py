"""Quick 193-position + Beryl-readiness check (prereq for the app-reset race).
Reports: 193 on Beryl br-lan? workMode? self-root? i1905d? conn_map? wpslist? 195 healthy?"""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

ssh = BerylSSH()
def run1(cmd, t=20):
    try:
        rc, out, err = ssh.run(cmd, timeout=t)
    except Exception as ex:
        return "(err %s)" % str(ex)[:40]
    s = out if isinstance(out, str) else (str(out) if out is not None else "")
    return (s or "").strip()

print("=== Beryl: is 193 on br-lan? ===")
lease = run1("cat /tmp/dhcp.leases 2>/dev/null | grep '8f:a9'")
print("leases:", lease or "(NONE - 193 NOT on Beryl br-lan)")
neigh = run1("ip neigh | grep '8f:a9'")
print("neigh:", neigh or "(none)")
i1 = run1("grep -ac 'ac:8f:a9' /var/log/i1905d.log")
print("i1905d 193 lines:", i1)
print("conn_map 193:", run1("prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'"))
print("conn_map 195:", run1("prplmesh_cli -c conn_map 2>/dev/null | grep -c 'e0:1f:2b'"))
sid = G.login("root", "__GLPW__")["result"]["sid"]
resp = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
print("wpslist n:", len(resp.get("wpslist") or []), "| nodes:", [w.get("node_name") for w in (resp.get("wpslist") or [])])

print("\n=== 193 UI (where is it / what root) ===")
from nokia_beacon2 import Beacon2
up = False
for h in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(h, "admin", P)
        if n.login():
            st = n.get("mesh_status_web_app.cgi")
            try: wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
            except Exception: wm = "?"
            print("%s : workMode=%s is_rgw=%s root=%s" % (h, wm,
                  json.dumps(st.get("is_rgwSerialNo")), json.dumps(st.get("root_info"))))
            up = True; break
        else: print(h, "login failed")
    except Exception as ex:
        print("%s unreachable (%s)" % (h, str(ex)[:40]))
if not up:
    print("193 UI down - not yet reachable from PC")
print("DONE")

