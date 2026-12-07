"""Re-arm Beryl for a genuine 195 cold-boot onboarding, then poll ~9 min for the join.
- re-assert njc=1 / onboard=1 (RAM-side, in case drift)
- read current onboarding code + trigger a scan
- poll every 6s: i1905d RX from e0:1f (195) / gl-mesh verdicts / wpslist flip
Clean marker math (no int(t=) bugs).
"""
import os, sys, json, time, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=25):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return ""

def brpc(m, p=None):
    try:
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge",{"username":"root"})["result"]
        cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        sid = G.rpc("login",{"username":"root","hash":hashlib.sha256(
            ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        return G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])).get("result")
    except Exception as e:
        return {"_exc": str(e)[:70]}

print("== re-arm Beryl ==")
bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci set gl-mesh.@base[0].onboard=1; uci commit gl-mesh", t=20)
njc = bsh("uci -q get gl-mesh.@base[0].new_join_confirmed")
onb = bsh("uci -q get gl-mesh.@base[0].onboard")
wh  = bsh("cat /proc/gl-black_white_list/mesh_node 2>/dev/null")
print("njc=%s onboard=%s" % (njc, onb))
print("whitelist:", " ".join(wh.split()))
try:
    print("trigger_onbd_scan ->", brpc("trigger_onbd_scan", {}))
except Exception as e: print("trigger exc", str(e)[:60])
code = brpc("get_onbd_code", {})
print("onboarding code:", json.dumps(code))

# baseline markers
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
print("markers i=%d m=%d" % (mk_i, mk_m))
print(">>> POWER-CYCLE 195 NOW (unplug ~10s, re-plug). Watching ~9 min.\n")

seen = 0
joined = False
DUR = 540
t0 = time.time()
while time.time() - t0 < DUR and not joined:
    time.sleep(6)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f'" % mk_i, t=12)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|authorized|adding agent|add nodes|onboard|scan (started|finished)|topolog|join|error'" % mk_m, t=12)
    if rx:
        seen += 1
        print("[%s] i1905d RX(195): %s" % (time.strftime("%H:%M:%S"), rx[-400:]))
    if gl:
        print("[%s] gl-mesh: %s" % (time.strftime("%H:%M:%S"), gl[-500:]))
    # wpslist flip?
    w = brpc("get_wps_status", {})
    wl = [(e.get("mac"), e.get("status")) for e in (w.get("wpslist") or []) if isinstance(e, dict)]
    nonidle = [x for x in wl if x[1] and x[1] != "idle"]
    if nonidle:
        joined = True
        print("*** JOIN FLIP: %s" % nonidle)
        print("topology:", json.dumps(brpc("get_topology", {}))[:500])
    # advance markers
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=12) or mk_i)
    mk_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null", t=12) or mk_m)

print("\nPOLL END: joined=%s genuine-beacon-RX-lines=%d" % (joined, seen))
b.close()
print("DONE")

