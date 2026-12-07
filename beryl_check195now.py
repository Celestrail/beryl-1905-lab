"""One-shot: read i1905d.log tail + mesh state + 195 reachability. No loops."""
import os, sys, socket, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G, hashlib, json

b = BerylSSH()
rc, out, _ = b.run("tail -n 50 /var/log/i1905d.log 2>/dev/null", timeout=30)
print("=== i1905d.log tail (50 lines) ===")
print(out or "(empty log)")

rc, out, _ = b.run("grep -aiE 'WSC|AP_AUTOCONFIG|alcl|adopt|enroll|onboard' /var/log/i1905d.log 2>/dev/null | tail -25", timeout=30)
print("\n=== i1905d join-related lines ===")
print(out or "(none)")

b.close()

# mesh state via RPC
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = (st.get("status") if isinstance(st, dict) else st)
    print("\n=== mesh.get_status ===")
    print("scan:", s.get("onbd_scan_status"), "node_add:", s.get("node_add_status"))
    wl = q("mesh", "get_wps_status")
    print("wpslist:", json.dumps(wl)[:600])
    topo = q("mesh", "get_topology")
    cl = topo.get("clients", []) if isinstance(topo, dict) else []
    nokia = [c.get("mac") for c in cl if (c.get("mac") or "").lower() in ("ac8fa9fa8261", "e01f2bd1b381")]
    print("topology nokia clients:", nokia or "NONE")
except Exception as e:
    print("mesh RPC err:", str(e)[:150])

# 195 reachability
print("\n=== 195 reachability ===")
for ip in ("192.168.8.195", "192.168.18.195"):
    try:
        s = socket.socket(); s.settimeout(1.5); s.connect((ip, 443)); s.close()
        print(ip, "443-open")
    except Exception:
        print(ip, "none")

