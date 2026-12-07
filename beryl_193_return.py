"""Watch for 193's return after the brEnable=1 reboot: Beryl lease at .193,
workMode, root_info, and any i1905d 193 frames (the 0x0007 search = Beryl can snatch)."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
from beryl_ssh import BerylSSH
ssh = BerylSSH()
def run1(cmd, t=20):
    r = ssh.run(cmd, timeout=t)
    s = r[0] if isinstance(r, tuple) else r
    return s.strip() if isinstance(s, str) else ""

import gl_router as G
from nokia_beacon2 import Beacon2
for i in range(8):
    time.sleep(30)
    leases = run1("cat /tmp/dhcp.leases 2>/dev/null | grep '8f:a9'", 15)
    f193 = run1("grep -ac '8f:a9' /var/log/i1905d.log", 15)
    ui = ""
    for host in ["192.168.8.193", "192.168.18.1"]:
        try:
            n = Beacon2(host, "admin", P)
            if n.login():
                wm = n.get("whw_beacon_mode_app.cgi?getWorkMode")
                st = n.get("mesh_status_web_app.cgi")
                ui = "workMode=%s root=%s beacons=%d" % (wm.get("workMode"),
                    json.dumps(st.get("root_info")), len(st.get("beacon_detail") or []))
                break
        except Exception:
            pass
    print("[%d] leases=%s i1905d_193=%s | %s" % (
        i * 30, (leases or "-")[:110], f193 or "0", ui or "UI down"))
    if f193 not in ("", "0") and "ROOT" not in ui:
        print("EVENT: 193 speaking 1905, not self-ROOT:"); print(run1("grep -a '8f:a9' /var/log/i1905d.log | tail -n 12")[:800]); break
print("DONE")

