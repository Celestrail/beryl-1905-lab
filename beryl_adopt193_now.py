"""Retrigger Beryl onboarding scan while 193 (MAC_30) is actively polling;
then poll for adoption (topology + wpslist + i1905d confirm lines)."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

MAC_193_NEW = "MAC_30"  # the 'green' Nokia, wired into Beryl eth1
MAC_193_OLD = "MAC_17"

b = BerylSSH()
LOG = os.path.join(os.getcwd(), "pc_l1_193adopt.log")
f = open(LOG, "a", buffering=1)
def log(m):
    print(m); f.write(time.strftime("%H:%M:%S") + " " + m + "\n")

# 1) retrigger the onb scan (gl-mesh restart fires a fresh 2-min scan)
rc, out, _ = b.run("cp -a /etc/config/gl-mesh /etc/config/gl-mesh.bak.adopt.$(date +%s 2>/dev/null||echo 1); "
                   "/etc/init.d/gl-mesh restart; sleep 4; echo scan-retriger", timeout=30)
log("retrigger: " + out.strip())

# 2) poll for adoption for ~4 min
end = time.time() + 240
adopted = False
for i in range(12):
    # mesh state
    try:
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt("__GLPW__", ch["salt"])
        sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
            ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        def q(m, p=None):
            r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
        st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
        scan, node = s.get("onbd_scan_status"), s.get("node_add_status")
        topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
        wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
        on_topo = [c.get("mac") for c in cl if (c.get("mac") or "").lower() in (MAC_193_NEW, MAC_193_OLD)]
        on_wps  = [w.get("mac") for w in wps  if (w.get("mac") or "").lower() in (MAC_193_NEW, MAC_193_OLD)]
        line = "scan=%s node_add=%s topo_nokia=%s wps_nokia=%s" % (scan, node, on_topo or "-", on_wps or "-")
        log(line)
        if on_topo or on_wps:
            adopted = True
            log("*** 193 ADOPTED BY BERYL: " + json.dumps(on_topo or on_wps))
            break
    except Exception as e:
        log("mesh err: " + str(e)[:80])

    # also tail i1905d for adopt/confirm/enroll
    rc, out, _ = b.run(
        "grep -aiE 'adopt|confirm|enroll|onboard|%s' /var/log/i1905d.log /var/log/gl-mesh* 2>/dev/null | tail -4" % MAC_193_NEW,
        timeout=25)
    for l in [l.strip() for l in out.splitlines() if l.strip()]:
        log("i1905d| " + l[:160])
    time.sleep(20)

b.close()
log("adopt poll done; adopted=%s" % adopted)


