"""Post-setWorkMode bounded check: (1) beacon login mock = PC-as-root? (2) Beryl claim state? (3) 193 rehome?"""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

# 1) beacon login mock check
import urllib.request
print("=== beacon login mock (PC-as-root variant live?) ===")
for p in ["login_app.cgi?chk", "get_devmap_cap_status_app.cgi"]:
    try:
        b = urllib.request.urlopen("http://127.0.0.1/" + p, timeout=8).read().decode()
        gws = ""
        for k in ("gwsnum", "devGwSnum"):
            i = b.find(k)
            if i >= 0:
                gws = b[i:i + 40].split('"', 2)[-1] if '"' in b[i:] else b[i:i + 30]
        print("%-30s -> gwsnum/devGwSnum = %s" % (p, gws))
    except Exception as e:
        print("%-30s ERR %s" % (p, str(e)[:60]))

# 2) Beryl claim state
print("\n=== Beryl: scan / topology / wpslist (193 family) ===")
FAMILY = ("MAC_17", "MAC_30", "MAC_20", "MAC_19")
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("scan:", s.get("onbd_scan_status"), "| node_add:", s.get("node_add_status"))
    onb = q("mesh", "get_onbd_code"); print("onb:", json.dumps(onb)[:120])
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    print("topo 193-family:", [c.get("mac") for c in cl if (c.get("mac") or "").lower() in FAMILY] or "NONE")
    print("wps 193-family:", [w.get("mac") for w in wps if (w.get("mac") or "").lower() in FAMILY] or "NONE")
except Exception as e:
    print("beryl rpc err:", str(e)[:120])

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== gl-mesh log (scan/adopt since 15:38) =='; tail -n 40 /var/log/gl-mesh 2>/dev/null | grep -aE 'scan|adopt|confirm|node|onboard' | tail -8; "
    "echo '== i1905d 193-family RX/TX (last 6) =='; grep -aE 'src: (ac:8f:a9:fa:82|e6:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -6",
    timeout=30)
print("\n" + out)

# 3) where did 193 rehome?
print("=== 193 rehome (PC 443 probes, 2s each) ===")
import socket
def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(2.0); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False
for ip in ["192.168.28.1", "192.168.8.193", "192.168.18.193", "192.168.8.1"]:
    print(ip, "443:", "OPEN" if t(ip, 443) else "closed")
b.close()
print("\nDONE")


