"""193 @ 28.1: what mode is it in? + Beryl scan status + is it still polling Beryl."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
import gl_router as G

# 1) read 193 at 28.1
pw = "__NOKIA_UI_PASS__"
n = Beacon2("192.168.28.1", "admin", pw)
if n.login():
    print("=== 193 @ 192.168.28.1 (login OK) ===")
    for label, path in [
        ("workMode", "whw_beacon_mode_app.cgi?getWorkMode"),
        ("gatewayrdy", "whw_gatewayrdy_status_app.cgi"),
        ("onb status", "whw_onboarding_status_app.cgi"),
        ("zerotouch get", "whw_zerotouchonb_status_app.cgi?gmode=get"),
        ("mesh_status", "mesh_status_web_app.cgi"),
    ]:
        try:
            d = n.get(path)
            print("%-14s -> %s" % (label, json.dumps(d)[:400]))
        except Exception as e:
            print("%-14s ERR %s" % (label, str(e)[:100]))
else:
    print("193 @ 28.1 login FAILED with W5V7... ; trying 195 creds")
    n = Beacon2("192.168.28.1", "admin", "__PSK_CANDIDATE__")
    print("login2 ok:", n.login())
    if n.login():
        print("workMode ->", json.dumps(n.get("whw_beacon_mode_app.cgi?getWorkMode"))[:300])

# 2) Beryl side: new scan started? still hearing 193?
b = BerylSSH()
rc, out, _ = b.run(
    "echo '== gl-mesh current log (scan lines) =='; tail -n 30 /var/log/gl-mesh 2>/dev/null | grep -aE 'scan|onboard|adopt|node' | tail -10; "
    "echo '== i1905d RX from 193-family (e6:1f / e0:1f / ac:8f) =='; grep -aE 'RX src: (e6|e0|ac):' /var/log/i1905d.log 2>/dev/null | tail -8",
    timeout=30)
print("\n=== Beryl side ===")
print(out)
b.close()

# 3) mesh status now
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("\n=== Beryl mesh now ===")
    print("scan:", s.get("onbd_scan_status"), " node_add:", s.get("node_add_status"))
    onb = q("mesh", "get_onbd_code")
    print("onbd:", json.dumps(onb)[:150])
except Exception as e:
    print("mesh err:", str(e)[:120])


