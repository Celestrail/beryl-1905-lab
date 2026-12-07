"""Direct ground-truth check after 195 power-cycle: did its i1905d agent come up and emit frames?"""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def c(cmd, t=25):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== 195 alive? (arp/dhcp from Beryl) ==")
print("arp:", c("ip neigh 192.168.8.195 2>/dev/null") or "(no entry)")
print("ping:", c("ping -c 1 -W 2 192.168.8.195 2>&1 | grep -a 'received'") or "(no reply)")

print("\n== i1905d RX from beacons EVER ==")
print("e0:1f count:", c("grep -ac 'RX src: e0:1f' /var/log/i1905d.log 2>/dev/null") or "0")
print("ac:8f count:", c("grep -ac 'RX src: ac:8f' /var/log/i1905d.log 2>/dev/null") or "0")
last = c("grep -a 'RX src: e0:1f\\|RX src: ac:8f' /var/log/i1905d.log 2>/dev/null | tail -6")
print("last 6 beacon RX lines:", last or "(NONE - 195 still silent on i1905)")

print("\n== gl-mesh verdict lines since 00:30 ==")
gl = c("grep -a '^2026/12/06 00:' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|adding agent|add nodes|onboard|scan|topolog|join' | tail -20")
print(gl or "(none since 00:00)")

print("\n== wpslist NOW ==")
def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")
try:
    w = brpc("get_wps_status", {})
    for e in (w.get("wpslist") or []):
        print("  %s %-10s %-8s %s" % (e.get("mac"), e.get("model"), e.get("status"), e.get("node_name")))
    print("onbd_code:", json.dumps(brpc("get_onbd_code", {})))
except Exception as e:
    print("brpc exc:", str(e)[:120])

print("\n== 195 web back up? (nonce) ==")
nz = c("curl -sk -m 12 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null | head -c 120")
print(nz or "(web not up yet - still booting?)")
b.close()
print("CHECK DONE")

