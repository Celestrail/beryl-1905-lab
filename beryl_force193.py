"""Force 193 to apply its AP_Bridge/uplink-behind-195 state via reboot, then watch Beryl's
autoconfig push complete (193 radios appear in conn_map). Reaches 193 on .8.193 or .18.1."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

# reach 193's UI on either address, confirm AP_Bridge, then reboot
host = None
for h in ["192.168.8.193", "192.168.18.1"]:
    try:
        n = Beacon2(h, "admin", PASS)
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            print("%s workMode: %s" % (h, wm))
            host = h
            break
    except Exception:
        pass

if host is None:
    print("193 UI not reachable on .8.193 or .18.1 — cannot trigger reboot remotely; "
          "would need a physical power-cycle of 193 instead.")
    sys.exit(0)

try:
    r = n.s.post("https://%s/reboot_system.cgi" % host, data="csrf_token=%s" % n.token, timeout=30)
    print("reboot_system resp:", r.status_code, r.text[:200])
except Exception as ex:
    print("reboot err (UI may drop mid-reboot = success):", str(ex)[:120])

print("waiting 90s for 193 to reboot...")
time.sleep(90)

# watch Beryl autoconfig: does 193's radios block fill in?
b = BerylSSH()
for i in range(6):
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9'", timeout=25)
    block = out.strip() or "(bare)"
    nr = block.count("RADIO[")
    print("[%d] 193 radios=%d : %s" % (i, nr, " | ".join(block.splitlines()[:8])[:200]))
    if nr >= 2:
        print(">>> 193 RADIOS SYNCED — Beryl autoconfig accepted")
        break
    time.sleep(30)
b.close()
print("DONE")

