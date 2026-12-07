import os, sys, json
sys.path.insert(0, os.getcwd())
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
from beryl_ssh import BerylSSH
ssh = BerylSSH()
def run1(cmd, t=20):
    r = ssh.run(cmd, timeout=t)
    s = r[0] if isinstance(r, tuple) else r
    if isinstance(s, int): return str(s)
    return (s or "").strip()

print("==== i1905d.log : ALL 193 lines (ts + type) ====")
print(run1("grep -a '8f:a9' /var/log/i1905d.log | tail -n 20") or "(none in current log)")
print("\n=== recent 193 activity incl. log tail ===")
print(run1("tail -n 30 /var/log/i1905d.log")[:2000])

import gl_router as G
sid = G.login("root", "__GLPW__")
resp = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
res = resp.get("result", resp) if isinstance(resp, dict) else {}
# wpslist may be nested
wl = None
if isinstance(res, dict):
    for k in ("wpslist", "wps_list", "list"):
        if k in res: wl = res[k]
    if wl is None:
        for v in res.values():
            if isinstance(v, list) and v and isinstance(v[0], (list, tuple)):
                wl = v; break
print("\nGL wpslist:", wl)
print("full get_wps_status result:", json.dumps(res, default=str)[:600])

print("\n==== prplmesh conn_map : 193 block ====")
print(run1("prplmesh_cli -c conn_map 2>/dev/null | grep -B2 -A8 '8f:a9'") or "(not in conn_map)")
print("\nconn_map device count:", run1("prplmesh_cli -c conn_map 2>/dev/null | grep -c 'Device'") )
print("\n193 Beryl lease:", run1("cat /tmp/dhcp.leases 2>/dev/null | grep '8f:a9'") or "(none)")

print("\n==== 193 UI state ====")
from nokia_beacon2 import Beacon2
for host in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(host, "admin", P)
        if n.login():
            st = n.get("mesh_status_web_app.cgi")
            print("%s : root=%s is_rgw=%s" % (host, json.dumps(st.get("root_info")), json.dumps(st.get("is_rgwSerialNo"))))
            print("beacons:", json.dumps(st.get("beacon_detail")))
            break
        else: print(host, "login failed")
    except Exception as ex:
        print(host, "unreachable:", str(ex)[:50])
print("DONE")

