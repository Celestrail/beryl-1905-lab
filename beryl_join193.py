"""'Continue': make Beryl actually adopt 193 as a mesh node (type:1).
193 is a healthy AP_Bridge under Beryl's LAN but still self-declares ROOT, so Beryl's
new_join_confirmed=1 has nothing valid to adopt. Fire 193's privileged join/zerotouch writers
with the claim target = Beryl serial (a2831544f5fdb6ed) [user also offered 195 ALCLB2A55934],
re-trigger Beryl's scan, poll for 193 -> type:1 / wpslist. All privileged POSTs logged [CODE]."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

H = "192.168.8.193"
PW = "__NOKIA_UI_PASS__"
BerylSN = "a2831544f5fdb6ed"
S195 = "ALCLB2A55934"
MAC193 = "MAC_17"

def code(m): print("[CODE] " + m)

def rootview(n):
    try:
        ms = n.get("mesh_status_web_app.cgi")
        return ([s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])],
                json.dumps((ms.get("root_info") or [{}])[0])[:120])
    except Exception as e:
        return (["ERR"], str(e)[:60])

n = Beacon2(H, "admin", PW)
print("login 193 @ 8.193:", "OK" if n.login() else "FAIL")
if not n.login(): sys.exit(1)
print("root view BEFORE:", rootview(n))
print("workMode:", n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode"))

# Candidate privileged writers on 193 (claim target = Beryl / 195). Capture each response.
writers = [
    # zerotouch add-beacon: tell 193 its parent/root beacon is Beryl, then 195
    ("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % BerylSN),
    ("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=%s" % S195),
    # plausible root/revert/join action names (response reveals the valid act set)
    ("whw_zerotouchonb_app.cgi", "act=SetRoot&RootSrn=%s" % BerylSN),
    ("whw_zerotouchonb_app.cgi", "act=RevertAgent"),
    ("whw_zerotouchonb_app.cgi", "act=JoinMesh"),
    # re-fire the proven demotion writer so 193 re-evaluates bridge/agent state
    ("whw_beacon_mode_app.cgi",   "act=setWorkMode&brEnable=1"),
]
for path, kv in writers:
    body = "csrf_token=%s&%s" % (n.token, kv)
    code("POST /%s | body: %s" % (path, body))
    try:
        r = n.s.post(n.base + "/" + path, data=body, timeout=20)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:140]))
    except Exception as e:
        print("   err:", str(e)[:90])

# Beryl: retrigger scan while 193 re-probes
b = BerylSSH()
rc, out, _ = b.run("/etc/init.d/gl-mesh restart; sleep 4; echo retriggered", timeout=30)
print("\n" + out.strip())

# Poll ~2.5min for 193 -> type:1 or wpslist
def bstate():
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
    w193 = [w for w in wps if (w.get("mac") or "").lower() == MAC193]
    return (e193[0].get("type") if e193 else None,
            bool(w193),
            s.get("onbd_scan_status") if s else "?",
            s.get("node_add_status") if s else "?")

end = time.time() + 150
for i in range(5):
    t193, inwps, scan, nadd = bstate()
    print("[%s] 193 type=%s in_wpslist=%s scan=%s node_add=%s" %
          (time.strftime("%H:%M:%S"), t193, inwps, scan, nadd))
    if t193 == 1 or inwps:
        print("*** 193 ADOPTED as mesh node ->", t193)
        break
    time.sleep(30)

# i1905d: any WSC/enroll from 193-family?
rc, out, _ = b.run(
    "echo '== i1905d WSC/adopt/enroll/confirm (last 8) =='; "
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|enroll|confirm' /var/log/i1905d.log 2>/dev/null | tail -8; "
    "echo '== gl-mesh adopt/scan (last 10) =='; "
    "tail -n 40 /var/log/gl-mesh 2>/dev/null | grep -aiE 'scan|adopt|confirm|WSC|onboard|node_add|join' | tail -10",
    timeout=30)
print("\n" + (out or "(no WSC/adopt lines)"))
b.close()
print("\nDONE")


