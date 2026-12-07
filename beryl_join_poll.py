"""PC-side background POLLER for Beryl: catch the moment 195's GENUINE PBC lands.
Every 5s SSH to Beryl, read NEW lines in gl-mesh + i1905d since a marker, and detect:
  - i1905d RX from e0:1f:2b / ac:8f:a9  (the real agent's onboarding frames - the key event)
  - gl-mesh: PRECONFIG-CANDIDATE authorized / adding agent / add nodes / scan finished / code
  - wpslist: any status != idle  (join flip)
Runs ~8 min. Prints compact event lines. Launched as a background job.
"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=20):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return ""

def brpc(m, p=None):
    try:
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge", {"username":"root"})["result"]
        cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
            ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
        return r.get("result", r.get("error"))
    except Exception as e:
        return {"_exc": str(e)[:60]}

# baseline markers
marker_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
marker_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
armed = "1" == bsh("uci -q get gl-mesh.@base[0].new_join_confirmed")
onb   = "1" == bsh("uci -q get gl-mesh.@base[0].onboard")
print("POLLER start: armed=%s onboard=%s markers m=%d i=%d" % (armed, onb, marker_m, marker_i))
print(">> NOW HOLD 195's WPS/EasyMesh BUTTON (~5s), or power-cycle 195, or enter Beryl's onboarding code in 195's app.\n")

code = json.dumps(brpc("get_onbd_code", {}))
print("onboarding code now:", code, "\n")
seen_rx = 0
joined = False
DUR = 480
t0 = time.time()
while time.time() - t0 < DUR and not joined:
    time.sleep(5)
    ts = time.strftime("%H:%M:%S")
    gm = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|authorized|adding agent|add nodes|onboard|scan (started|finished)|join|topolog|code|error|nil'" % marker_m, t=15)
    ix = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f\\|RX src: ac:8f'" % marker_i, t=15)
    marker_m = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or marker_m)
    marker_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or marker_i)
    if ix:
        seen_rx += 1
        print("[%s] i1905d RX from real beacon:\n%s" % (ts, ix))
    if gm:
        print("[%s] gl-mesh:\n%s" % (ts, gm))
    ws = brpc("get_wps_status", {})
    wl = [(e.get("mac"), e.get("status")) for e in (ws.get("wpslist") or []) if isinstance(e, dict)]
    nonidle = [x for x in wl if x[1] and x[1] != "idle"]
    if nonidle:
        joined = True
        print("[%s] *** JOIN FLIP: %s" % (ts, nonidle))
        print("*** topology:", json.dumps(brpc("get_topology", {}))[:400])
    # refresh markers so we don't re-print
    if not (ix or gm):
        print("[%s] ... (no new onboarding events; wps=%s)" % (ts, "idle" if not nonidle else "JOINING"))
print("POLLER end (joined=%s, beacon-RX seen=%d)" % (joined, seen_rx))
b.close()

