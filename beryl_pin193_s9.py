"""Pin down S9 (phone) + 193 current state on Beryl: dnsmasq leases, ARP, 193 topology/wps, re-probe 8.212."""
import os, sys, time, json, socket, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from nokia_beacon2 import Beacon2

MAC193 = "MAC_17"
b = BerylSSH()

rc, out, _ = b.run(
    "echo '== leases (recent 8.x/18.x) =='; "
    "awk '{print $2, $3, $1}' /etc/dnsmasq.leases 2>/dev/null | grep -E '^192\\.168\\.(8|18)\\.' | tail -25; "
    "echo '== ARP =='; ip -o neigh 2>/dev/null | grep -E '192\\.168\\.(8|18)\\.' | tail -20",
    timeout=30)
print(out)

# re-probe 8.212 (193) now that a minute has passed
def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(2.5); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False
for ip in ("192.168.8.212", "192.168.8.193"):
    print(ip, "443:", "OPEN" if t(ip, 443) else "closed")

# try 8.212 as 193
H193 = None
for ip in ("192.168.8.212", "192.168.8.193"):
    for pw in ("__NOKIA_UI_PASS__", "__PSK_CANDIDATE__"):
        try:
            n = Beacon2(ip, "admin", pw)
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
                wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
                print(ip, "serials:", sn, "workMode:", wm, "root_info:", json.dumps(ms.get("root_info"))[:150])
                if "ALCLB2B28282" in sn:
                    H193 = ip
                break
        except Exception as e:
            print(ip, "login err", str(e)[:60])
        time.sleep(1)
print("\n193 live at:", H193)

# Beryl mesh state re-check
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    e193 = [c for c in cl if (c.get("mac") or "").lower() == MAC193]
    print("\nBeryl: 193 topo:", json.dumps(e193) or "absent",
          "| wpslist 193:", json.dumps([w for w in wps if (w.get("mac") or '').lower() == MAC193]) or "NONE",
          "| scan:", s.get("onbd_scan_status") if s else "?")
except Exception as e:
    print("rpc err:", str(e)[:100])

b.close()
print("DONE")



