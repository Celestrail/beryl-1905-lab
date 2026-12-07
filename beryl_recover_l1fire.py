"""Fix gl-mesh init breakage (base64 missing), revive i1905d/gl-mesh/wld, verify spam gone,
then fire the L1 zerotouch onboarding on 193 + 195 (AddBeacon Beryl + start/poll) and poll
Beryl for adoption (type:1 / wpslist)."""
import os, sys, time, json, hashlib
import requests, urllib3
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
urllib3.disable_warnings()

BERYL_SN = "a2831544f5fdb6ed"
PAIRS = [("193", "192.168.8.193", "__NOKIA_UI_PASS__"), ("195", "192.168.8.195", "__PSK_CANDIDATE__")]

b = BerylSSH()

print("========== STEP A: diagnose base64 + init breakage ==========")
rc, out, _ = b.run(
    "echo '== base64 location =='; which base64 2>/dev/null; ls -la /usr/bin/base64 /bin/base64 2>/dev/null; "
    "busybox 2>/dev/null | grep -i 'base64' | head -2; "
    "echo '== rc.common lines 335-345 =='; sed -n '335,345p' /etc/rc.common 2>/dev/null; "
    "echo '== procs NOW =='; pgrep -a i1905d; pgrep -a gl-mesh; pgrep -a wld; echo '(procs listed above, if any)'",
    timeout=45)
print(out)

# fix: busybox applet or /rom copy
rc, out, _ = b.run(
    "if command -v busybox >/dev/null 2>&1; then busybox base64 --help >/dev/null 2>&1 && "
    "{ ln -sf $(command -v busybox) /usr/bin/base64; echo 'shimmed busybase64 -> /usr/bin/base64 via busybox (base64 applet works)'; }; fi; "
    "if [ ! -x /usr/bin/base64 ]; then ls /rom/usr/bin/base64 2>/dev/null && ln -sf /rom/usr/bin/base64 /usr/bin/base64; fi; "
    "command -v base64 && echo base64-now-ok; "
    "/etc/init.d/gl-mesh start 2>&1 | head -5; sleep 10; "
    "echo '== procs after start =='; pgrep -a i1905d; pgrep -a gl-mesh; pgrep -a wld; "
    "echo '== gl-mesh log tail =='; tail -n 6 /var/log/gl-mesh; "
    "echo '== i1905d log tail =='; tail -n 4 /var/log/i1905d.log",
    timeout=90)
print(out)

# spam stopped?
time.sleep(8)
rc, out, _ = b.run("grep -c 'restore backhaul BSS' /var/log/gl-mesh 2>/dev/null; sleep 6; echo now:; grep -c 'restore backhaul BSS' /var/log/gl-mesh 2>/dev/null", timeout=60)
print("spam counts (before vs +6s):")
print(out)

print("\n========== STEP B: L1 zerotouch fire on both beacons ==========")
UA = "Dalvik/2.1.0 (Linux; U; Android 16; 2312DRA50G Build/BP2A.250605.031.A3)"
for tag, ip, pw in PAIRS:
    s = requests.Session(); s.verify = False
    s.headers.update({"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded", "Cookie": ";"})
    BASE = "https://" + ip
    try:
        r = s.get(BASE + "/login_app.cgi?chk", timeout=12)
        print("\n[%s] chk -> %d %s" % (tag, r.status_code, r.text[:120]))
        r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % pw, timeout=12)
        sc = r.headers.get("Set-Cookie") or "(none)"
        print("[%s] L1 login -> %d cookie=%s" % (tag, r.status_code, sc[:60]))
        for body, label in [
            ("act=AddBeacon&BeaconSrn=%s" % BERYL_SN, "AddBeacon Beryl(serial, no-ALCL)"),
        ]:
            print("[CODE:%s] POST /whw_zerotouchonb_app.cgi | %s" % (tag, label))
            try:
                rr = s.post(BASE + "/whw_zerotouchonb_app.cgi", data=body, timeout=15)
                print("[%s]   -> %d %s" % (tag, rr.status_code, rr.text.strip()[:130]))
            except Exception as e:
                print("[%s]   err: %s" % (tag, str(e)[:70]))
        for gm in ("start", "poll", "poll"):
            try:
                rr = s.get(BASE + "/whw_zerotouchonb_status_app.cgi?gmode=%s" % gm, timeout=15)
                print("[%s] GET status gmode=%s -> %d %s" % (tag, gm, rr.status_code, rr.text.strip()[:130]))
            except Exception as e:
                print("[%s] GET status gmode=%s ERR %s" % (tag, gm, str(e)[:70]))
            time.sleep(3)
        try:
            j = s.get(BASE + "/mesh_status_web_app.cgi", timeout=15).json()
            print("[%s] root_info NOW: %s" % (tag, json.dumps(j.get("root_info"))[:150]))
        except Exception as e:
            print("[%s] mesh_status ERR %s" % (tag, str(e)[:70]))
    except Exception as e:
        print("[%s] login/chk ERR: %s" % (tag, str(e)[:90]))

print("\n========== STEP C: poll Beryl adoption ~3min ==========")
for i in range(6):
    try:
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt("__GLPW__", ch["salt"])
        sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
            ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        def q(m, p=None):
            r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
        st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else None
        topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
        wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
        fam = [c for c in cl if (c.get("mac") or "").lower() in ("MAC_17", "MAC_24")]
        wfam = [w for w in wps if (w.get("mac") or "").lower() in ("MAC_17", "MAC_24")]
        print("[%s] scan=%s add=%s fam=%s wpsfam=%d" % (
            time.strftime("%H:%M:%S"), s.get("onbd_scan_status") if s else "?",
            s.get("node_add_status") if s else "?",
            [c.get("mac") + ":t" + str(c.get("type")) for c in fam] or "-", len(wfam)))
        if wfam:
            print("*** ADOPTED:", json.dumps(wfam)); break
        time.sleep(30)
    except Exception as e:
        print("poll rpc err (controller restarting?):", str(e)[:80]); time.sleep(15)

rc, out, _ = b.run(
    "echo '== i1905d nokia-family RX (last 8) =='; "
    "grep -aE 'RX src: (ac:8f:a9:fa:82|e0:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -8; "
    "echo '== WSC/adopt/confirm (last 8) =='; "
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|confirm|onboard' /var/log/i1905d.log 2>/dev/null | tail -8",
    timeout=45)
print("\n" + (out or "(no family/WSC lines)"))
b.close()
print("\nDONE")



