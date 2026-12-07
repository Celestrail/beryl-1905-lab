"""OPTION-1 fire on 193 @ 28.1: demote RGW -> bridge/joiner, then have Beryl claim it.
Target root = Beryl (live onb code), NOT 193-as-self. Captures the privileged setWorkMode POST verbatim ([CODE])."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

HOST = "192.168.28.1"
PW = "__NOKIA_UI_PASS__"

def code(m):
    print("[CODE] " + m)

n = Beacon2(HOST, "admin", PW)
print("login 193 @ 28.1:", "OK" if n.login() else "FAIL")
if not n.login():
    sys.exit(1)

def wm():
    try:
        return n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
    except Exception as e:
        return "ERR:" + str(e)[:40]
def rgw():
    try:
        ms = n.get("mesh_status_web_app.cgi")
        return [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
    except Exception:
        return []

print("workMode BEFORE:", wm(), "| is_rgwSerialNo:", rgw())

# THE privileged writer: demote to bridge/joiner. Try the app CGI name first,
# fall back to the web_app name used in the archive.
bodies = [
    ("whw_beacon_mode_app.cgi",        "act=setWorkMode&brEnable=1"),
    ("whw_beacon_mode_app_web_app.cgi","act=setWorkMode&brEnable=1"),
]
for path, kv in bodies:
    data = "csrf_token=%s&%s" % (n.token, kv)
    code("POST /%s | body: %s" % (path, data))
    try:
        r = n.s.post(n.base + "/" + path, data=data, timeout=25)
        print("  resp: %d %s" % (r.status_code, r.text.strip()[:160]))
        if r.status_code == 200:
            break
    except Exception as e:
        print("  err: " + str(e)[:120])

print("\n193 may drop conn while applying - waiting 20s, re-login...")
time.sleep(20)
n2 = Beacon2(HOST, "admin", PW)
relogin = n2.login()
print("re-login:", "OK" if relogin else "down (still applying)")
if relogin:
    print("workMode AFTER:", n2.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode"))
    ms = n2.get("mesh_status_web_app.cgi")
    print("is_rgwSerialNo AFTER:", [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])])
    print("beacon_detail AFTER:", json.dumps(ms.get("beacon_detail"))[:300])

# ---- Beryl side: retrigger scan while 193 is now a joiner ----
print("\n=== Beryl: onb code (target) + retrigger scan ===")
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    onb = q("mesh", "get_onbd_code")
    print("Beryl onb code (claim target):", json.dumps(onb)[:150])
except Exception as e:
    print("onb read err:", str(e)[:100])

b = BerylSSH()
rc, out, _ = b.run("/etc/init.d/gl-mesh restart; sleep 4; echo retriggered", timeout=30)
print("scan retrigger:", out.strip())

# poll for 193 adoption (~3 min): 193 MAC family = MAC_17 (root/wan) OR the eth1 MAC seen earlier MAC_30
FAMILY = ("MAC_17", "MAC_30", "MAC_20", "MAC_19")
end = time.time() + 180
for i in range(6):
    try:
        st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
        topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
        wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
        hit_t = [c.get("mac") for c in cl if (c.get("mac") or "").lower() in FAMILY]
        hit_w = [w.get("mac") for w in wps if (w.get("mac") or "").lower() in FAMILY]
        print("[%s] scan=%s node_add=%s topo_hit=%s wps_hit=%s" %
              (time.strftime("%H:%M:%S"), s.get("onbd_scan_status"), s.get("node_add_status"),
               hit_t or "-", hit_w or "-"))
        if hit_t or hit_w:
            print("*** 193 ADOPTED BY BERYL ->", hit_t or hit_w)
            break
    except Exception as e:
        print("poll err:", str(e)[:80])
    time.sleep(30)

# i1905d: confirm the 193-family actually reached Beryl + any WSC/adopt
rc, out, _ = b.run(
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|confirm|onboard' /var/log/i1905d.log /var/log/gl-mesh 2>/dev/null | grep -aiE '%s' | tail -10" % FAMILY[0],
    timeout=30)
print("\ni1905d/gl-mesh 193 adopt lines:\n" + (out.strip() or "(none)"))
b.close()
print("\nDONE")


