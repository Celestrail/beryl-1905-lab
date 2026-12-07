"""193 SELF-ROOT TRIPWIRE - the interrupt engine for the app-reset race.
Polls 193 UI every 2s. State machine on is_rgwSerialNo / root_info:
   SELF      : is_rgw=[ALCLB2B28282] + root=ROOT   (locked, waiting)
   OPEN      : is_rgw empty/other OR root != self   (DELETE LANDED - the window)
   WRITEBACK : SELF returns after OPEN               (write-back to self - NO-GO confirmed)
On every OPEN transition, immediately sample Beryl i1905d (did 193 emit 0x0007?) +
conn_map + wpslist. Runs ~6 min max. This is the 'interrupt halfway' detector."""
import os, sys, time, json, threading
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

ssh = BerylSSH()
def run1(cmd, t=15):
    try:
        rc, out, err = ssh.run(cmd, timeout=t)
    except Exception:
        return ""
    s = out if isinstance(out, str) else (str(out) if out is not None else "")
    return s.strip() if s else ""

def gl_wps():
    try:
        sid = G.login("root", "__GLPW__")["result"]["sid"]
        resp = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        res = resp.get("result", {})
        wl = res.get("wpslist") if isinstance(res, dict) else None
        return wl
    except Exception:
        return None

def read193():
    """return (is_rgw_list, root_info, workMode, host) or None if UI down"""
    for h in ["192.168.8.193", "192.168.18.1"]:
        try:
            n = Beacon2(h, "admin", P)
            if not n.login():
                continue
            st = n.get("mesh_status_web_app.cgi")
            wm = None
            try:
                wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
            except Exception:
                pass
            return (st.get("is_rgwSerialNo"), st.get("root_info"), wm, h)
        except Exception:
            continue
    return None

SELF = "ALCLB2B28282"
prev_state = "SELF"
open_count = 0
print("tripwire armed - polling 193 every 2s (max 6 min). State: %s" % prev_state)
print("Beryl baseline: i1905d_193=%s wps=%s" % (run1("grep -ac 'ac:8f:a9' /var/log/i1905d.log"), gl_wps() and len(gl_wps())))

for tick in range(180):
    time.sleep(2)
    r = read193()
    if r is None:
        print("[t+%3ds] 193 UI DOWN (rebooting?)" % (tick * 2))
        continue
    rgw, root, wm, host = r
    self_now = any((x.get("SerialNumber") == SELF) for x in (rgw or []))
    selfroot = any((x.get("RootMacAddress") in ("MAC_17",)) for x in (root or []))

    if (not self_now) or (not selfroot):
        # DELETE LANDED - window open
        open_count += 1
        i1 = run1("grep -ac 'ac:8f:a9' /var/log/i1905d.log")
        s7 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007'")
        s8 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0008'")
        cm = run1("prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'")
        wl = gl_wps()
        print("[t+%3ds] *** WINDOW OPEN #%d *** is_rgw=%s root=%s wm=%s @%s" % (
            tick * 2, open_count, json.dumps(rgw), json.dumps(root), wm, host))
        print("           Beryl NOW: i1905d_193=%s 07=%s 08=%s conn_map=%s wps_n=%s"
              % (i1, s7, s8, cm, (len(wl) if wl else "?")))
        if i1 not in ("0", "") or s8 not in ("0", ""):
            print("           >>> 193 SPEAKING 1905 TO BERYL WHILE UNLOCKED:")
            print(run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | tail -n 10")[:800])
        if open_count >= 4:
            print("window held open - adoption should be landing; holding...")
            if wl and len(wl) > 2:
                print("*** wpslist grew to %d - SNATCHED ***" % len(wl)); break
    else:
        if prev_state != "SELF":
            print("[t+%3ds] *** WRITE-BACK TO SELF *** (re-locked)" % (tick * 2))
        prev_state = "SELF"

print("DONE")


