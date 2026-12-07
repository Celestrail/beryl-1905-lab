"""Focused: arm Beryl's WSC registrar via RPC (dst=all) + open the onbd scan window,
then print the exact button sequence. Watcher is started separately in background."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t)
            return (out or "").strip()
        except Exception as e:
            time.sleep(2)
    return ""

print("== gate flags ==")
print(bsh("grep -aE \"onboard|new_join_confirmed\" /etc/config/gl-mesh") or "(missing!)")

print("== arm registrar: trigger_onbd_scan + enable_wps dst=all (x3) ==")
print("trigger_onbd_scan ->", bsh("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -4"))
for i in range(3):
    r = bsh("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -4", t=15)
    print("enable_wps pbc@all attempt%d -> %s" % (i + 1, r.replace("\n", " ")[:160] or "(empty=ok)"))
    time.sleep(2)

print("== read back wps status field ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aA14 '\"wps\"' | head -16"))
print("\n== onbd_scan status now ==")
print(bsh("ubus call gl-mesh onbd_scan_status 2>/dev/null | head -8"))
print("\nPRESS BUTTONS NOW: Beryl WPS (optional) + 195 PBC within 30s of each other.")
b.close()
print("DONE")
