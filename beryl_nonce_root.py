"""Re-verify 2-day-old state + the login-nonce question:
1) Beryl: uci cheat still set? daemons up? i1905d SEARCH? topology/wps for the beacons?
2) beacons: locate 193/195 (8.x / 28.1), workMode, and RAW-probe login_app.cgi?nonce
   with the archive's exact shape - the demotion may have killed the L1 nonce channel
   (it only answered when the beacon was root).
3) If nonce is dead post-demotion: re-promote 193 to RGW, re-probe nonce, and if alive,
   run the full L1 RSA login and fire the zerotouch start that 403'd all session types.
All privileged POSTs logged [CODE]."""
import os, sys, time, json, hashlib, socket
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

def code(m): print("[CODE] " + m)
def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(2.0); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False

print("========== BERYL STATE ==========")
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("Beryl RPC OK | scan:", s.get("onbd_scan_status") if s else "?",
          "| node_add:", s.get("node_add_status") if s else "?")
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    fam = [c for c in cl if (c.get("mac") or "").lower() in ("MAC_17", "MAC_24", "MAC_22")]
    print("topology nokia/pc-family:", json.dumps(fam) or "NONE")
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    print("wpslist:", json.dumps(wps)[:300])
except Exception as e:
    print("Beryl RPC err:", str(e)[:120])

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== uci cheat flags =='; "
    "uci show gl-mesh 2>/dev/null | grep -E 'new_join_confirmed|onboard=|enabled='; "
    "echo '== daemons =='; pgrep -a i1905d; pgrep -a gl-mesh; pgrep -a wld; "
    "echo '== rax3 spam still there? =='; grep -c 'restore backhaul BSS' /var/log/gl-mesh 2>/dev/null; "
    "echo '== i1905d SEARCH (last 4) =='; grep -a 'AP_AUTOCONFIG' /var/log/i1905d.log 2>/dev/null | tail -4; "
    "echo '== i1905d nokia-family RX since 16:30 =='; "
    "awk -v t='2026/12/05 16:30' '$0>t' /var/log/i1905d.log 2>/dev/null | grep -acE 'RX src: (ac:8f:a9:fa:82|e0:1f:2b:d1)'",
    timeout=45)
print(out)
b.close()

print("\n========== BEACON LOCATE + RAW NONCE PROBE ==========")
cands = []
for ip in ("192.168.8.193", "192.168.8.195", "192.168.28.1"):
    if t(ip, 443): cands.append(ip)
print("443-open candidates:", cands)

def nonce_probe(ip, label):
    import requests, urllib3
    urllib3.disable_warnings()
    s = requests.Session(); s.verify = False
    s.headers.update({"Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})
    print("\n-- nonce probe %s (%s)" % (ip, label))
    for ep in ("login_app.cgi?chk", "login_app.cgi?nonce"):
        try:
            r = s.post("https://%s/%s" % (ip, ep), data="userName=admin", timeout=12)
            body = r.text.strip()
            print("  POST /%s -> %d | body[:120]=%s" % (ep, r.status_code, (body or "(EMPTY)")[:120]))
        except Exception as e:
            print("  POST /%s ERR %s" % (ep, str(e)[:80]))
    return s

res = {}
for ip in cands:
    n = Beacon2(ip, "admin", "__NOKIA_UI_PASS__")
    if n.login():
        wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
        ms = n.get("mesh_status_web_app.cgi")
        sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
        res[ip] = (wm, sn, n)
        print("%s: workMode=%s | is_rgwSerialNo=%s" % (ip, wm, sn))
    else:
        n = Beacon2(ip, "admin", "__PSK_CANDIDATE__")
        if n.login():
            wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
            res[ip] = (wm, sn, n)
            print("%s: workMode=%s | is_rgwSerialNo=%s (pw2)" % (ip, wm, sn))

print("\n========== VERDICT: is nonce dead because of the demotion? ==========")
if cands:
    # try re-promoting the 193-side beacon (whichever serves ALCLB2B28282)
    for ip, (wm, sn, n) in res.items():
        if "ALCLB2B28282" in sn and wm == "AP_Bridge":
            code("POST %s /whw_beacon_mode_app.cgi | csrf&act=setWorkMode&brEnable=0  (RE-PROMOTE to root)" % ip)
            r = n.s.post(n.base + "/whw_beacon_mode_app.cgi",
                         data="csrf_token=%s&act=setWorkMode&brEnable=0" % n.token, timeout=20)
            print("   -> %d %s" % (r.status_code, r.text.strip()[:140]))
            print("   waiting 25s for mode apply...")
            time.sleep(25)
            print("   re-probe nonce on", ip, "and 28.1...")
            for ip2 in (ip, "192.168.28.1"):
                nonce_probe(ip2, "post-promote")
            break
print("\nDONE")



