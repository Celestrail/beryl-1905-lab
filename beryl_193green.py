"""193 green: is Beryl hearing it now? Where did 193's IP land?"""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== i1905d: 193 RX/TX now =='; grep -a 'MAC_17\\|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -12; "
    "echo '== DHCP leases: find MAC_17 =='; grep -i 'MAC_17\\|ac8fa9fa8261' /tmp/dhcp.leases 2>/dev/null; "
    "echo '== recent i1905d RX (last 6) =='; grep -a 'RX src' /var/log/i1905d.log 2>/dev/null | tail -6",
    timeout=30)
print(out)
b.close()

# mesh table now
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("mesh: scan=", s.get("onbd_scan_status"), " node_add=", s.get("node_add_status"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    print("topology clients now:", [c.get("mac") for c in cl] or "NONE")
except Exception as e:
    print("mesh err:", str(e)[:150])


