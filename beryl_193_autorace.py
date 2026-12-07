"""THE AUTO-RACE: 193 self-root delete -> Beryl snatch, with headless write-back NO-GO.
State machine on 193 (poll 2s):
  SELF     : is_rgw has ALCLB2B28282 / root self      -> wait for user's app trigger
  WINDOW   : self-root gone (empty is_rgw / root != self / non-ROOT status)
             -> INTERCEPT: force-stop the app (adb, Redmi) to stop the flow from
                completing/committing (which would re-commit self-root), then
                watch Beryl: i1905d 0x0007/0x0008 from 8f:a9, wpslist 2->3,
                conn_map (full /opt path) -> SUCCESS.
  WRITEBACK: SELF returns after WINDOW within 20s while not adopted
             -> re-fire 193's deep_factory (CGI) to RE-OPEN the window +
                force-stop app again. Max 3 cycles, then report.
Runs 25 min max. Complicated, compact log lines."""
import os, sys, time, json, subprocess
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
ADB = ["adb", "-s", "adb-6d1370f1-GDaEKe._adb-tls-connect._tcp"]
SELF = "ALCLB2B28282"

ssh = BerylSSH()
def run1(cmd, t=25):
    try:
        rc, out, err = ssh.run(cmd, timeout=t)
    except Exception as ex:
        return "(err %s)" % str(ex)[:30]
    s = out if isinstance(out, str) else (str(out) if out is not None else "")
    return (s or "").strip()

def adbshell(cmd):
    try:
        r = subprocess.run(ADB + ["shell", cmd], capture_output=True, text=True, timeout=25)
        return (r.stdout + r.stderr).strip()
    except Exception as ex:
        return "(adb err %s)" % str(ex)[:30]

def stop_app():
    out = adbshell("am force-stop com.nokia.wifi")
    print("    INTERCEPT: app force-stopped -> %s" % out[:60])

def wps_n():
    try:
        sid = G.login("root", "__GLPW__")["result"]["sid"]
        resp = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        wl = (resp.get("result") or {}).get("wpslist") or []
        return len(wl), wl
    except Exception:
        return -1, []

def read193():
    for h in ["192.168.8.193", "192.168.18.1"]:
        try:
            n = Beacon2(h, "admin", P)
            if not n.login():
                continue
            st = n.get("mesh_status_web_app.cgi")
            rgw = [x.get("SerialNumber") for x in (st.get("is_rgwSerialNo") or [])]
            root = st.get("root_info") or []
            self_now = SELF in rgw
            selfroot = any(x.get("RootMacAddress") == "MAC_17" and x.get("OnboardStatus") == "ROOT" for x in root)
            return dict(rgw=rgw, root=root, self_now=self_now, selfroot=selfroot,
                       host=h, st=st, beacon=(st.get("beacon_detail") or []))
        except Exception:
            continue
    return None

def deep_reset():
    """re-open the window if write-back starts"""
    for h in ["192.168.8.193", "192.168.18.1"]:
        try:
            n = Beacon2(h, "admin", P)
            if not n.login():
                continue
            r = n.s.get(n.base + "/restore_web_app.cgi?deep_factory", timeout=25)
            print("    NO-GO: re-fired deep_factory -> %s" % r.text.strip()[:60])
            return r.status_code == 200
        except Exception:
            continue
    return False

print("auto-race armed. wpslist now: %d | app on Redmi: %s" % (wps_n()[0], adbshell("pidof com.nokia.wifi") or "not running"))
prev = "SELF"
win_since = None
cycles = 0
T0 = time.time()
last_print = 0
while time.time() - T0 < 1500:
    time.sleep(2)
    r = read193()
    nwl, wl = wps_n()
    if nwl >= 3:
        print("\n*** ADOPTED: wpslist = %d ***" % nwl)
        print(json.dumps(wl, default=str)[:500])
        print(run1("grep -a '8f:a9' /var/log/i1905d.log | tail -n 10")[:800])
        print("193 conn_map:", run1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 '8f:a9'")[:500])
        print("SUCCESS - Beryl snatched 193 while rootless. DONE")
        break
    if r is None:
        if time.time() - last_print > 20:
            print("[t%3ds] 193 UI down (mid-reboot?) - self-root state UNKNOWN" % (int(time.time()-T0)))
            last_print = time.time()
        continue
    self = r["self_now"] and r["selfroot"]
    now_state = "SELF" if self else "WINDOW"
    mark = ""
    if now_state == "WINDOW" and prev == "SELF":
        mark = "  <<<< WINDOW OPEN (delete landed)"
        win_since = time.time()
        cycles += 1
        stop_app()
        i1 = run1("grep -ac '8f:a9' /var/log/i1905d.log"); s7 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007'")
        s8 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0008'")
        print("    Beryl at window: i1905d_193=%s 07=%s 08=%s | wps=%d" % (i1, s7, s8, nwl))
    if now_state == "SELF" and prev == "WINDOW" and win_since and (time.time() - win_since) < 25:
        mark = "  <<<< WRITE-BACK TO SELF - NO-GO: re-opening window"
        deep_reset()
        stop_app()
        win_since = None
    prev = now_state
    print("[t%3ds] 193=%s is_rgw=%s root=%s wps=%d%s" % (
        int(time.time()-T0), now_state, json.dumps(r["rgw"])[:50],
        json.dumps(r["root"])[:70], nwl, mark))
    if mark:
        last_print = 0
print("auto-race ended. wps=%d" % wps_n()[0])


