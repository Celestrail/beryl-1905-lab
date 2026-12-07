"""Blacklist rax3 (bbss5g backhaul BSS) from gl-mesh wld restore loop:
backup wireless uci, delete bbss5g section, commit, restart gl-mesh,
verify spam gone + i1905d alive + onbd_scan_status changed."""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()

rc, out, _ = b.run(
    "cp /etc/config/wireless /etc/config/wireless.bak.bbss5g.20261205 && echo 'backup written'; "
    "echo '== BEFORE: spam rate =='; "
    "grep -c 'restore backhaul BSS access failed' /var/log/gl-mesh 2>/dev/null; "
    "echo '== delete bbss5g =='; "
    "uci delete wireless.bbss5g 2>&1; uci commit wireless 2>&1 && echo committed; "
    "/etc/init.d/gl-mesh restart 2>&1; sleep 8; "
    "echo '== procs after =='; pgrep -a i1905d; pgrep -a gl-mesh; pgrep -a wld; "
    "echo '== i1905d log tail =='; tail -n 6 /var/log/i1905d.log 2>/dev/null; "
    "echo '== gl-mesh log tail (spam?) =='; tail -n 10 /var/log/gl-mesh 2>/dev/null",
    timeout=60)
print(out)

time.sleep(5)
rc, out, _ = b.run(
    "echo '== spam rate NOW =='; "
    "grep -c 'restore backhaul BSS access failed' /var/log/gl-mesh 2>/dev/null; "
    "sleep 10; "
    "echo '== spam count after +10s (should be ~unchanged if stopped) =='; "
    "grep -c 'restore backhaul BSS access failed' /var/log/gl-mesh 2>/dev/null; "
    "echo '== wpslist / scan =='; "
    "ifconfig rax3 2>/dev/null | head -2; iw dev 2>/dev/null | grep -A1 rax3 | head -4",
    timeout=60)
print(out)

# RPC: scan status
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("onbd_scan_status:", s.get("onbd_scan_status"), "| node_add:", s.get("node_add_status"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    fam = [c for c in cl if (c.get("mac") or "").lower() in ("MAC_17", "MAC_24")]
    print("topology nokia-family:", fam or "NONE")
except Exception as e:
    print("rpc err:", str(e)[:100])
b.close()
print("DONE")


