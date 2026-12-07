"""WPS/EasyMesh join capture on Beryl via SSH: tail i1905d.log (WSC handshake),
poll mesh wpslist + topology + onbd code. Run while 195 boots -> records the
auto-adopt moment under new_join_confirmed=1. Output: pc_l1_wps_join.log"""
import os, sys, time, re, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
LOG = os.path.join(os.getcwd(), "pc_l1_wps_join.log")
f = open(LOG, "a", buffering=1)
def log(m):
    print(m); f.write(time.strftime("%H:%M:%S") + " " + m + "\n")

def mesh_state():
    try:
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt("__GLPW__", ch["salt"])
        sid = G.rpc("login", {"username": "root",
                "hash": hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        def q(m, p=None):
            r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
        topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
        on = [c.get("mac") for c in cl if (c.get("mac") or "").lower() in ("ac8fa9fa8261", "e01f2bd1b381")]
        wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
        onb = q("mesh", "get_onbd_code").get("onbd_code", {})
        return on, wps, onb
    except Exception as e:
        return "err:" + str(e)[:60], [], {}

# baseline i1905d log position
rc, out, _ = b.run("wc -l < /var/log/i1905d.log 2>/dev/null || echo 0")
off = int(out.strip() or 0)
log("WPS-join capture start; i1905d.log offset=%d" % off)

end = time.time() + 900  # 15 min
seen_adopt = False
while time.time() < end:
    # 1) new i1905d lines since offset (the actual WSC/WPS join frames)
    rc, out, _ = b.run("tail -n +$((%d+1)) /var/log/i1905d.log 2>/dev/null | grep -aiE 'WSC|WPS|AP_AUTOCONFIG|adopt|enroll|onboard|alcl|serial' | tail -30" % off, timeout=30)
    new = [l for l in out.splitlines() if l.strip()]
    if new:
        for l in new:
            log("i1905d| " + l.strip()[:200])
        rc2, out2, _ = b.run("wc -l < /var/log/i1905d.log")
        off = int(out2.strip() or off)
    # 2) mesh state
    on, wps, onb = mesh_state()
    if isinstance(on, str):
        log("mesh read " + on)
    else:
        nokia_wps = [w for w in wps if (w.get("mac") or "").lower() in ("ac8fa9fa8261", "e01f2bd1b381")]
        line = "mesh online_nokia=%s wps_nokia=%s onb=%s(rem=%s)" % (
            on or "none", [w.get("mac") for w in nokia_wps] or "none", onb.get("code"), onb.get("remain"))
        if not seen_adopt and on:
            seen_adopt = True
            log("*** NOKIA JOINED BERYL: " + json.dumps(on) + " | " + line)
        else:
            log(line)
    time.sleep(15)

b.close()
log("WPS-join capture done")

