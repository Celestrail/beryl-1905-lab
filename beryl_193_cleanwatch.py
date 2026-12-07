"""CLEAN observe-only intercept: watch 193's self-root (is_rgwSerialNo) flip to empty
(WINDOW-OPEN = the app's zerotouch reset cleared it) and catch Beryl's i1905d
0x0007/0x0008 + conn_map at that instant. NO deep_factory reboots. ~10 min, 3s poll.
Uses the proven Beacon2 (web-admin) read - is_rgwSerialNo is world-readable status."""
import sys, os, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
def nokia_state():
    for host in ("192.168.8.193", "192.168.18.1"):
        try:
            n = Beacon2(host, "admin", P)
            if not n.login():
                continue
            st = n.get("mesh_status_web_app.cgi")
            wm = n.get("whw_beacon_mode_app.cgi?getWorkMode")
            if st:
                return host, wm.get("workMode") if isinstance(wm, dict) else None, st
        except Exception:
            continue
    return None, None, None

ssh = BerylSSH()
def beryl_side():
    try:
        rc, o, e = ssh.run(
            "grep -ac '8f:a9' /var/log/i1905d.log 2>/dev/null; "
            "grep -a '8f:a9' /var/log/i1905d.log 2>/dev/null | grep -cE '0x0007|0x0008|AP_AUTOCONFIG' 2>/dev/null; "
            "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'",
            timeout=25)
        parts = [p.strip() for p in (o or "").split("\n") if p.strip()][:3]
        while len(parts) < 3:
            parts.append("?")
        return parts
    except Exception:
        return ["?", "?", "?"]

t0 = time.time(); last = None
print("CLEAN observe-only armed (no reboots). Poll every 3s, 10 min.")
while time.time() - t0 < 600:
    host, wm, st = nokia_state()
    if st:
        isrgw = st.get("is_rgwSerialNo")
        sers = [s.get("SerialNumber") for s in (isrgw or [])] if isinstance(isrgw, list) else []
        state = "WINDOW" if (not sers or all(s in ("", None) for s in sers)) else "SELF"
        b = beryl_side()
        tag = ""
        if state == "WINDOW" and last == "SELF":
            tag = "<< WINDOW-OPEN (self-root CLEARED) - beryl now:"
            b2 = beryl_side()
            print("   AT WINDOW: i1905d_193_lines=%s autoconf_lines=%s conn_map_193=%s" % (b2[0], b2[1], b2[2]))
        if state == "SELF" and last == "WINDOW":
            tag = "<< WRITE-BACK TO SELF (re-locked)"
        last = state
        print("[%3ds] %-6s wm=%s is_rgw=%s beryl(i1905d=%s,auto=%s,conn=%s) %s"
              % (int(time.time()-t0), state, wm, sers, b[0], b[1], b[2], tag))
    else:
        print("[%3ds] 193 UI unreachable (rebooting/off) - beryl side still live" % int(time.time()-t0))
    time.sleep(3)
print("CLEAN intercept done.")

