"""Ground + act: (1) i1905d ubus methods, (2) fire GL relay onboarding (InitiateWPSPBC isRelay=true)
so Beryl's 1905 onboarding beacons reach 193 THROUGH 195, (3) watch 193 radios."""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
import gl_router as G

PW = os.environ.get("GLPW", "__GLPW__")
b = BerylSSH()

# (1) i1905d ubus method list (grounding: is there a direct start-onboard / provision method?)
rc, out, err = b.run("ubus call i1905d 2>&1 | sed -n '1,60p'", timeout=20)
print("=== i1905d ubus methods ===")
print(out.strip()[:1200])

# (2) fire relay onboarding on every WPS object
print("\n=== firing GL relay WPS onboarding ===")
for obj in ["WiFi.AccessPoint.1.WPS", "WiFi.AccessPoint.2.WPS", "WiFi.AccessPoint.WPS"]:
    rc, out, err = b.run("ubus call '%s' InitiateWPSPBC '{\"isRelay\": true}'" % obj, timeout=15)
    print("  %s -> %s %s" % (obj, out.strip(), (err.strip()[:60] if err.strip() else "")))

# GL mesh status: is the onboarding window now open? what code is it advertising?
try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    ms = G.rpc("call", [sid, "mesh", "get_status", {}])
    res = ms.get("result", {})
    print("\nGL mesh.status: wps=%s onbd_code=%s node_add_status=%s" % (
        json.dumps(res.get("wps")), res.get("onbd_code"), res.get("node_add_status")))
except Exception as ex:
    print("GL status err:", str(ex)[:100])

# (3) watch 193 radios ~2 min
print("\n=== watching 193 radios (2 min) ===")
last = None
t0 = time.time()
while time.time() - t0 < 120:
    time.sleep(20)
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9'", timeout=25)
    block = out.strip() or "(bare)"
    nr = block.count("RADIO[")
    nc = block.count("CLIENT[")
    s = "193 radios=%d clients=%d" % (nr, nc)
    if s != last:
        print("[%s] %s" % (time.strftime("%H:%M:%S"), s))
        last = s
        if nr > 0:
            print("193 RADIO SYNCED -> adoption likely complete")
            print(block[:400])
            break
b.close()
print("DONE")

