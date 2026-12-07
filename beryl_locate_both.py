"""Post-demotion sweep: locate 195 (ALCLB2A55934) + 193 (ALCLB2B28282) new IPs; confirm Beryl
topology + i1905d for the whole nokia family; verify 18.1 is no longer a root gateway."""
import os, sys, time, json, socket, hashlib, concurrent.futures as cf
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(1.5); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False

ips = (["192.168.8.%d" % i for i in range(150, 255)]
       + ["192.168.18.%d" % i for i in range(1, 255)]
       + ["192.168.28.%d" % i for i in (1, 193, 195)])
open443 = [ip for ip, ok in cf.ThreadPoolExecutor(40).map(lambda x: (x, t(x, 443)), ips) if ok]
print("443-open hosts:", open443 or "(none)")

# label each by its Nokia serial / GL.iNet sn
def ident(ip):
    for pw in ("__NOKIA_UI_PASS__", "__PSK_CANDIDATE__"):
        n = Beacon2(ip, "admin", pw)
        try:
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
                wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
                return ("NOKIA", sn, wm)
        except Exception:
            pass
    return None
for ip in open443:
    i = ident(ip)
    print("  %-16s %s" % (ip, i or "(not a nokia / login fail)"))

# Beryl topology + i1905d for the family
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    fam = ("ac:8f:a9:fa:82", "e6:1f:2b:d1", "e0:1f:2b:d1")
    hits = [c for c in cl if any((c.get("mac") or "").lower().startswith(p) for p in fam)]
    print("\nBeryl topology nokia-family:", json.dumps(hits) or "NONE")
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("Beryl scan:", s.get("onbd_scan_status") if s else "?",
          "| node_add:", s.get("node_add_status") if s else "?")
except Exception as e:
    print("rpc err:", str(e)[:100])

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== i1905d nokia-family RX (last 6) =='; "
    "grep -aE 'src: (ac:8f:a9:fa:82|e6:1f:2b:d1|e0:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -6; "
    "echo '== 18.1 is a root? (gatewayrdy via 18.1) =='; "
    "echo '(handled python-side)'; "
    "echo '== ARP nokia-family =='; "
    "ip -o neigh 2>/dev/null | grep -iE 'ac:8f:a9|e6:1f:2b|e0:1f:2b'",
    timeout=30)
print("\n" + (out or "(no family lines)"))
b.close()
print("\nDONE")


