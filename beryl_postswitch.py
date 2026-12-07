"""Post cabling-switch (193 now behind 195): discover new state across all three.
Success signals: 193 in Beryl GL wpslist / 193 radios in Beryl conn_map / 195 lists 193 in beacon_detail.
Runs ~6 min, prints on state change.
"""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
PW = os.environ.get("GLPW", "__GLPW__")
M193 = "ac8fa9fa8261".replace(":", ""); M195 = "e01f2bd1b381"

def b195_view():
    """195's own mesh view: is it now listing 193 as a downstream beacon? Does it hold root?"""
    for host in ["192.168.8.195"]:
        try:
            n = Beacon2(host, "admin", PASS)
            if n.login():
                st = n.get("mesh_status_web_app.cgi")
                bd = st.get("beacon_detail") or []
                entries = st.get("beaconEntries") or []
                downs = [b for b in bd if M193 in str(b).lower().replace(":","") or "82:61" in str(b) or "8261" in str(b).replace(":","")]
                return "195: root=%s beacons=%s (193-listed=%s)" % (
                    st.get("root_info"), entries, bool(downs))
        except Exception:
            pass
    return "195: unreachable"

def b193_ui():
    """Try to find 193's UI on its likely post-switch addresses."""
    for host in ["192.168.8.193", "192.168.18.1", "192.168.8.194", "192.168.8.200"]:
        try:
            n = Beacon2(host, "admin", PASS)
            if n.login():
                try:
                    ri = n.get("mesh_status_web_app.cgi").get("root_info")
                    wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
                    return "193@%s mode=%s root=%s" % (host, wm, ri)
                except Exception as ex:
                    return "193@%s read-err" % host
        except Exception:
            continue
    return "193 UI: none found"

def beryl_view():
    b = BerylSSH()
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E 'ac:8f:a9|e0:1f:2b|RADIO' | grep -c 'ac:8f:a9.*RADIO\\|RADIO.*ac:8f:a9'", timeout=25)
    # simpler: count 193 radio lines
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/ac:8f:a9/{f=1} f&&/RADIO/{print} /Device\\[/{if($0!~/ac:8f:a9/){f=0}}' | wc -l", timeout=25)
    rad193 = out.strip() or "0"
    rc, out, err = b.run("ip -o -4 neigh | grep -iE 'MAC_17|MAC_24'", timeout=15)
    leases = "193:" + ("Y" if "ac:8f:a9" in out else "n") + " 195:" + ("Y" if "e0:1f:2b" in out else "n")
    b.close()
    in_wl = "no"
    try:
        G.login("root", PW)
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(PW, ch["salt"])
        h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
        r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        wl = [e.get("mac","") for e in r.get("result",{}).get("wpslist",[])]
        in_wl = "Y" if any(M193 in m.lower().replace(":","") for m in wl) else "no"
    except Exception:
        in_wl = "?"
    return "Beryl: 193radios=%s %s 193inGL=%s" % (rad193, leases, in_wl)

print("=== POST-SWITCH MONITOR START [%s] ===" % time.strftime("%H:%M:%S"))
last = None
t0 = time.time()
while time.time() - t0 < 360:
    time.sleep(30)
    v = "%s || %s || %s" % (b193_ui(), b195_view(), beryl_view())
    if v != last:
        print("[%s]" % time.strftime("%H:%M:%S"), v)
        last = v
        bb = beryl_view()
        if "193inGL=Y" in bb or ("193radios=0" not in bb and "193radios=" in bb):
            pass
        rad = bb.split("193radios=")[1].split()[0] if "193radios=" in bb else "0"
        if "193inGL=Y" in bb or (rad.isdigit() and int(rad) > 0):
            print("SUCCESS: 193 in Beryl GL wpslist OR 193 has radios in Beryl conn_map")
            break
        if "193-listed=True" in v:
            print("SIGNAL: 195 now lists 193 as downstream beacon (195 is onboarding 193)")
print("MONITOR DONE")


