"""Check: did Beryl respond to 195? 195's IP on Beryl LAN? Beryl node table state?"""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()

# 1) Beryl TX directed at 195 (unicast to e01f2bd1b381, not just the multicast)
rc, out, _ = b.run(
    "grep -a 'TX src: MAC_09 dst: MAC_24' /var/log/i1905d.log 2>/dev/null | tail -8; "
    "echo ---; grep -a 'MAC_24' /var/log/i1905d.log 2>/dev/null | grep -a 'AP_AUTOCONFIG\\|WPS\\|RENEW\\|SEARCH' | tail -8; "
    "echo ---glmesh-log---; grep -aiE 'e0:1f:2b|adoption|adopt|node_add|confirm' /var/log/gl-mesh* 2>/dev/null | tail -10",
    timeout=30)
print("=== Beryl -> 195 directed frames / adopt lines ===")
print(out.strip() or "(none)")

# 2) 195's IP via DHCP lease table on Beryl
rc, out, _ = b.run("cat /tmp/dhcp.leases 2>/dev/null; echo ---; cat /etc/config/dhcp | grep -A2 'list interface' 2>/dev/null | head", timeout=20)
print("=== DHCP leases (find MAC_24 + MAC_17) ===")
for l in out.splitlines():
    if "e0:1f:2b" in l.lower() or "ac:8f:a9:fa" in l.lower() or "e01f2b" in l.lower():
        print(l)
print("(full lease lines, first 12:)")
print("\n".join(out.splitlines()[:12]))
b.close()

# 3) Beryl mesh table now
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    print("\n=== Beryl mesh state ===")
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("scan:", s.get("onbd_scan_status"), "| node_add:", s.get("node_add_status"))
    print("wps_status:", json.dumps(q("mesh", "get_wps_status"))[:400])
    onb = q("mesh", "get_onbd_code")
    print("onbd:", json.dumps(onb)[:150])
except Exception as e:
    print("mesh RPC err:", str(e)[:150])


