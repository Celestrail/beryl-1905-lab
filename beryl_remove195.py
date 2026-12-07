"""Remove 195 from root: demote it at 192.168.18.1 via the privileged setWorkMode writer
(same shape captured on 193: POST /whw_beacon_mode_app.cgi act=setWorkMode&brEnable=1).
Also re-pin 193 (it vanished from Beryl topology after the gl-mesh restart)."""
import os, sys, time, json, socket, hashlib
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

def code(m): print("[CODE] " + m)

PW195 = "__PSK_CANDIDATE__"
n = Beacon2("192.168.18.1", "admin", PW195)
ok = n.login()
print("195 login @ 18.1:", "OK" if ok else "FAIL (try other creds)")
if ok:
    try:
        wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
        print("195 workMode BEFORE:", wm)
    except Exception as e:
        print("workMode ERR", str(e)[:80]); wm = "?"
    try:
        ms = n.get("mesh_status_web_app.cgi")
        print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo")))
        print("root_info:", json.dumps(ms.get("root_info"))[:200])
        print("beacon_detail:", json.dumps(ms.get("beacon_detail"))[:300])
    except Exception as e:
        print("mesh_status ERR", str(e)[:80])

    # demote 195 out of root -> bridge/joiner (the captured privileged writer)
    body = "csrf_token=%s&act=setWorkMode&brEnable=1" % n.token
    code("POST 18.1 /whw_beacon_mode_app.cgi | body: %s" % body)
    try:
        r = n.s.post("https://192.168.18.1/whw_beacon_mode_app.cgi", data=body, timeout=20)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:150]))
    except Exception as e:
        print("   err:", str(e)[:100])
    print("195 may drop off while applying - waiting 15s")
    time.sleep(15)
    n2 = Beacon2("192.168.18.1", "admin", PW195)
    if n2.login():
        print("195 workMode AFTER:", n2.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode"))
        ms2 = n2.get("mesh_status_web_app.cgi")
        print("is_rgwSerialNo AFTER:", json.dumps(ms2.get("is_rgwSerialNo")))
    else:
        print("195 @ 18.1 down after demotion (may rehome to Beryl LAN)")

# where is 193 now?
def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(2.0); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False
print("\n193 re-pin probes: 28.1:", "OPEN" if t("192.168.28.1", 443) else "closed",
      "| 8.193:", "OPEN" if t("192.168.8.193", 443) else "closed",
      "| 8.212:", "OPEN" if t("192.168.8.212", 443) else "closed (PC beacon)")

# Beryl: did 195 or 193 land in topology?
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
except Exception as e:
    print("rpc err:", str(e)[:90])

# i1905d: 195 wired port?
b = BerylSSH()
rc, out, _ = b.run(
    "echo '== i1905d 195/193-family RX (last 6) =='; "
    "grep -aE 'src: (ac:8f:a9:fa:82|e6:1f:2b:d1|e0:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -6; "
    "echo '== WSC/adopt (last 6) =='; "
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|confirm' /var/log/i1905d.log 2>/dev/null | tail -6",
    timeout=30)
print(out or "(no family traffic in i1905d)")
b.close()
print("\nDONE")


