"""Both beacons back: verify 8.193 + 8.195 are AP_Bridge (no self-root flag), then fire
the WSC re-arm (zerotouch start + AddBeacon->Beryl serial, no ALCL) on each, and let Beryl
adopt. All privileged POSTs logged [CODE]."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

BERYL = "a2831544f5fdb6ed"
PAIRS = [
    ("192.168.8.193", "__NOKIA_UI_PASS__", "193"),
    ("192.168.8.195", "__PSK_CANDIDATE__", "195"),
]
FAM = ("MAC_17", "MAC_24")

def code(m): print("[CODE] " + m)

def probe(ip, user, pw, tag):
    n = Beacon2(ip, user, pw)
    if not n.login():
        print("%s @ %s: login FAIL" % (tag, ip)); return None
    wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
    ms = n.get("mesh_status_web_app.cgi")
    sn = [s.get("SerialNumber") for s in (ms.get("is_rgwSerialNo") or [])]
    ri = (ms.get("root_info") or [{}])[0]
    print("%s @ %s: workMode=%s | is_rgwSerialNo=%s | root_info=%s" % (
        tag, ip, wm, sn, json.dumps(ri)[:110]))
    print("  beacon_detail:", json.dumps(ms.get("beacon_detail"))[:220])
    return n

print("=== pre-state ===")
sess = {}
for ip, pw, tag in PAIRS:
    sess[tag] = probe(ip, "admin", pw, tag)

print("\n=== WSC re-arm on each (zerotouch start + AddBeacon Beryl, L1Key/PSK variants) ===")
KY193, PSK193 = "__KY_193__", "__PSK_1P__"
for tag, (ip, user, pw) in zip(("193", "195"), PAIRS):
    n = sess.get(tag)
    if not n: continue
    n.login()  # fresh csrf
    for body, label in [
        ("act=AddBeacon&BeaconSrn=%s" % BERYL, "AddBeacon Beryl(no-ALCL)"),
        ("act=AddBeacon&BeaconSrn=%s&L1Key=%s&PreSharedKey=%s" % (BERYL, KY193, PSK193),
         "AddBeacon Beryl+L1Key+PSK"),
    ]:
        b = "csrf_token=%s&%s" % (n.token, body)
        code("%s POST /whw_zerotouchonb_app.cgi | %s" % (tag, label))
        try:
            r = n.s.post("https://%s/whw_zerotouchonb_app.cgi" % ip, data=b, timeout=15)
            print("   -> %d %s" % (r.status_code, r.text.strip()[:130]))
        except Exception as e:
            print("   err:", str(e)[:80])
    for gmode in ("start", "poll", "poll"):
        code("%s GET  /whw_zerotouchonb_status_app.cgi?gmode=%s" % (tag, gmode))
        try:
            r = n.s.get("https://%s/whw_zerotouchonb_status_app.cgi?gmode=%s" % (ip, gmode), timeout=15)
            print("   -> %d %s" % (r.status_code, r.text.strip()[:130]))
        except Exception as e:
            print("   err:", str(e)[:80])
        time.sleep(2)

print("\n=== Beryl: retrigger scan, then poll adoption (type:1) ~3min ===")
b = BerylSSH()
rc, out, _ = b.run("/etc/init.d/gl-mesh restart; sleep 5; echo retriggered", timeout=30)
print(out.strip())

def bstate():
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else s
    fam = [c for c in cl if (c.get("mac") or "").lower() in FAM]
    w1 = [w for w in wps if (w.get("mac") or "").lower() in FAM]
    return fam, w1, s

end = time.time() + 180
while True:
    fam, w1, s = bstate()
    line = " | ".join("%s type=%s" % (c.get("mac"), c.get("type")) for c in fam) or "no-family"
    print("[%s] %s | wpslist=%d | scan=%s" % (time.strftime("%H:%M:%S"), line, len(w1), s.get("onbd_scan_status")))
    types = {c.get("type") for c in fam}
    if types == {1} or (w1 and types <= {1}):
        print("*** ADOPTED as mesh nodes ->", json.dumps(fam))
        break
    if time.time() >= end:
        print("(poll window ended, adoption not complete yet)")
        break
    time.sleep(30)

rc, out, _ = b.run(
    "echo '== i1905d nokia-family (last 8) =='; "
    "grep -aE 'src: (ac:8f:a9:fa:82|e0:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -8; "
    "echo '== WSC/adopt (last 8) =='; "
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|confirm' /var/log/i1905d.log 2>/dev/null | tail -8",
    timeout=30)
print("\n" + (out or "(no family/WSC lines)"))
b.close()
print("\nDONE")





