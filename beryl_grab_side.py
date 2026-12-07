import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== i1905d SEARCH/RX last 300 lines: nokia-family + AUTOCONFIG/SEARCH/ONBD =='; "
    "grep -aE 'AP_AUTOCONFIG|TOPOLOGY|src: (ac:8f:a9:fa:82|e0:1f:2b:d1|bc:fd:0c:4f:24|94:83:c4:8f:cb)' /var/log/i1905d.log 2>/dev/null | tail -30; "
    "echo '== any NEW nokia-family RX in last 3 min? =='; "
    "awk -v t='2026/12/05 16:50' '$0>t' /var/log/i1905d.log 2>/dev/null | grep -acE 'RX src: (ac:8f:a9:fa:82|e0:1f:2b:d1|bc:fd:0c:4f:24)'",
    timeout=40)
print(out)
# topology + wpslist + scan
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else s
    print("Beryl scan:", s.get("onbd_scan_status"), "add:", s.get("node_add_status"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    fam = [c for c in cl if (c.get("mac") or "").lower() in
           ("MAC_17", "MAC_24", "MAC_22", "MAC_18")]
    print("topology family:", json.dumps(fam) or "NONE")
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    print("wpslist:", json.dumps(wps)[:400])
except Exception as e:
    print("rpc err:", str(e)[:120])
b.close()
print("DONE")


