"""Fire the APP-STYLE writers found in the Nokia APK against 193, then watch Beryl:
 1) whw_beacon_mode_app.cgi  POST act=setWorkMode&brEnable=0   (app-style routed toggle)
 2) whw_zerotouchonb_app.cgi POST act=AddBeacon&BeaconSrn=ALCLB2PC0001  (expect 403, record)
 3) 3-min watch: 193 1905 frames / 0x0007 on Beryl i1905d + conn_map + wpslist + 193 UI root_info"""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

n = Beacon2("192.168.8.193", "admin", P)
if not n.login():
    print("193 .193 login FAILED"); sys.exit(1)

def post(ep, body, label):
    try:
        r = n.s.post(n.base + "/" + ep, data="csrf_token=%s&%s" % (n.token, body), timeout=20)
        print("%s -> HTTP %s : %s" % (label, r.status_code, r.text.strip()[:160]))
    except Exception as ex:
        print("%s ERR: %s" % (label, str(ex)[:80]))

def getmode():
    try:
        d = n.get("whw_beacon_mode_app.cgi?getWorkMode")
        return d.get("workMode") if isinstance(d, dict) else None
    except Exception:
        return "(unreachable)"

print("workMode now:", getmode())
post("whw_beacon_mode_app.cgi", "act=setWorkMode&brEnable=0", "APP mode-setter brEnable=0 (routed)")
time.sleep(5)
print("workMode after:", getmode())
post("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=ALCLB2PC0001", "zerotouch AddBeacon (expect 403)")
# restore bridge mode so we don't leave 193 in routed unexpectedly
post("whw_beacon_mode_app.cgi", "act=setWorkMode&brEnable=1", "restore brEnable=1 (bridge)")
print("workMode final:", getmode())

print("\n=== 3-min Beryl watch ===")
from beryl_ssh import BerylSSH
ssh = BerylSSH()
for i in range(6):
    time.sleep(30)
    log = (ssh.run("grep -a '8f:a9' /var/log/i1905d.log | tail -n 40", timeout=20) or "").strip()
    n193 = log.count("8f:a9")
    s07 = log.count("0x0007"); s08 = log.count("0x0008")
    cm = (ssh.run("prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'", timeout=20) or "0").strip()
    try:
        import gl_router as G
        G.login("root", os.environ.get("GLPW", "__GLPW__"))
        wps = G.rpc("call", [G.sid, "mesh", "get_wps_status", {}])
        wl = wps.get("result", {}).get("wpslist", [])
    except Exception:
        wl = []
    print("[+%02d:00] 193 i1905d frames=%d search07=%d resp08=%d conn_map=%d wps_total=%d"
          % (i * 30, n193, s07, s08, cm, len(wl)))
    if n193 or cm not in ("0", ""):
        print("EVENT! 193 frames:"); print(log[-1500:])
        break

ui = n.get("mesh_status_web_app.cgi") if n.login() else {}
print("\n193 UI after writes: workMode=%s root=%s" % (
    getmode(), json.dumps(ui.get("root_info"))))
print("DONE")


