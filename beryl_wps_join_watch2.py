"""Robust WPS-join watch: single SSH session, poll every 20s, log i1905d RX from 195 +
mesh wpslist/topology. Runs until a Nokia MAC appears OR 12 min elapsed."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
LOG = os.path.join(os.getcwd(), "pc_l1_wps_join.log")
f = open(LOG, "a", buffering=1)
def log(m):
    print(m); f.write(time.strftime("%H:%M:%S") + " " + m + "\n")

# offset in i1905d.log at start
rc, out, _ = b.run("wc -l < /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
off = int(out.strip() or 0)
log("watch v2 start; offset=%d" % off)

MAC195 = "MAC_24"
MAC193 = "MAC_17"
seen = False

end = time.time() + 720  # 12 min
try:
    while time.time() < end:
        # read new i1905d lines since off
        rc, out, _ = b.run(
            "tail -n +$((%d+1)) /var/log/i1905d.log 2>/dev/null" % off, timeout=25)
        lines = [l for l in out.splitlines() if l.strip()]
        if lines:
            for l in lines:
                s = l.lower()
                # log any line mentioning 195/193 MAC or WSC/SEARCH/RENEW
                if (MAC195 in s or MAC193 in s
                        or "autoconfig" in s or "wps" in s or "adopt" in s
                        or "onboard" in s):
                    log("i1905d| " + l.strip()[:180])
            # advance offset by number of lines we consumed
            rc2, out2, _ = b.run("wc -l < /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
            off = int(out2.strip() or off)

        # mesh state
        try:
            ch = G.rpc("challenge", {"username": "root"})["result"]
            crypt = G.sha256_crypt("__GLPW__", ch["salt"])
            sid = G.rpc("login", {"username": "root",
                    "hash": hashlib.sha256(
                        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
            def q(m, p=None):
                r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
            topo = q("mesh", "get_topology")
            cl = topo.get("clients", []) if isinstance(topo, dict) else []
            on = [c.get("mac") for c in cl
                 if (c.get("mac") or "").lower() in (MAC193.upper(), MAC195.upper())]
            wl = q("mesh", "get_wps_status")
            wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
            nokia_wps = [w.get("mac") for w in wps
                         if (w.get("mac") or "").upper() in (MAC193, MAC195)]
            onb = q("mesh", "get_onbd_code")
            onb = onb.get("onbd_code", {}) if isinstance(onb, dict) else {}
            log("mesh on=%s wps=%s onb=%s(rem=%s)" % (
                on or "none", nokia_wps or "none", onb.get("code"), onb.get("remain")))
            if on or nokia_wps:
                seen = True
                log("*** NOKIA IN BERYL TOPOLOGY/WPS: on=%s wps=%s" % (on, nokia_wps))
                break
        except Exception as e:
            log("mesh read err: " + str(e)[:80])
        time.sleep(20)
except KeyboardInterrupt:
    log("watch interrupted")
finally:
    b.close()
log("watch v2 done; seen_nokia=%s" % seen)


