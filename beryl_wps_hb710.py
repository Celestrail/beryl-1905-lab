"""WPS PBC capture/send on Beryl for HB710 Deco join:
1. read gl-mesh wps state (closed)
2. fire InitiateWPSPBC on WiFi.AccessPoint.{1,2}.WPS + bare (isRelay true, then false)
3. print FIRE marker (user presses HB710 Deco button NOW - within ~120s window)
4. 4-min watch: gl-mesh wps field populated, i1905d HB710 AP_AUTOCONFIG, conn_map radios/'Jim',
   GL wpslist 3rd entry. Early-exit on adoption."""
import os, sys, re, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def gl_wpslist():
    try:
        import gl_router as G, hashlib
        G.login("root", os.environ.get("GLPW", "__GLPW__"))
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
        hh = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": hh})["result"]["sid"]
        r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        return [(e.get("mac"), e.get("status")) for e in r.get("result", {}).get("wpslist", [])]
    except Exception as ex:
        return "GLERR:" + str(ex)[:40]

def gl_wps_field(b):
    rc, out, err = b.run("ubus call gl-mesh get_status 2>/dev/null | head -c 6000", timeout=20)
    m = re.search(r'"wps"\s*:\s*(\[.*?\]|\{.*?\})\s*[,}]', out, re.S)
    if not m:
        m2 = re.search(r'"wps"\s*:\s*(\S+)', out)
        return (m2.group(1)[:200] if m2 else "(field not found)")
    v = m.group(1)
    return ("EMPTY []" if v.strip() in ("[]", "") else v[:300])

def hb710_state(b):
    rc, cm, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'e1:5d' | head -10", timeout=30)
    radios = len(re.findall(r"RADIO\[\d\]", cm)); jims = cm.count("Jim")
    rc, ap, _ = b.run("grep -aE 'e1:5d' /var/log/i1905d.log | grep -aE 'AP_AUTOCONFIGURATION' | tail -2", timeout=15)
    return radios, jims, ap.strip()

b = BerylSSH()
print("==== PRE-FIRE ====")
print("gl-mesh wps field:", gl_wps_field(b))
print("GL wpslist:", gl_wpslist())
r, j, ap = hb710_state(b)
print("HB710 conn_map radios=%d Jim=%d autoconfig-lines=%s" % (r, j, ap or "(none)"))

print("\n==== FIRE: opening Beryl WPS enrollment window ====")
for obj in ["WiFi.AccessPoint.1.WPS", "WiFi.AccessPoint.2.WPS", "WiFi.AccessPoint.WPS"]:
    for relay in ["true", "false"]:
        rc, out, err = b.run("ubus call '%s' InitiateWPSPBC '{\"isRelay\": %s}' 2>&1 | head -c 300" % (obj, relay), timeout=20)
        print("  %s isRelay=%s -> %s" % (obj, relay, out.strip()[:120]))
time.sleep(5)
print("\n*** WINDOW OPEN - PRESS HB710 DECO BUTTON NOW (window ~120s) ***")

prev = None
done = False
t_end = time.time() + 240
while time.time() < t_end and not done:
    time.sleep(20)
    t0 = time.strftime("%H:%M:%S")
    wf = gl_wps_field(b)
    wl = gl_wpslist()
    r, j, ap = hb710_state(b)
    wl3 = any("e1:5d" in m.lower() for m, _ in wl) if isinstance(wl, list) else False
    key = (wf, wl, r, j, bool(ap))
    if key != prev:
        print("[%s] wps=%s | conn_map radios=%d Jim=%d auto=%s | HB710-in-wpslist=%s"
              % (t0, str(wf)[:120], r, j, "Y" if ap else "-", wl3))
        if ap:
            for l in ap.splitlines()[-2:]:
                print("      ", l[:140])
        prev = key
        if (r and j) or wl3:
            print("\n>>> HB710 ADOPTED (radios under Jim / wpslist entry) after WPS")
            done = True
    left = int(t_end - time.time())
    if left <= 0:
        break
if not done:
    print("\nWINDOW ENDED without adoption. Final wps=%s | wpslist=%s" % (gl_wps_field(b), gl_wpslist()))
b.close()
print("DONE")

