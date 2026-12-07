"""Find Beryl's remote onboarding/WPS trigger + 193's exact current 1905 security state. Bounded, read-only."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:160])
    print()
    return out

# gl-mesh exposes methods via its JSON 'methods' block when you call it with an empty/invalid method
run("gl_mesh_methods", "ubus call gl-mesh __list__ 2>&1 | head -60")
# try the documented-ish onboarding method names one at a time (cheap, read/trigger)
for m in ["start_onboard","onboard","start_wps","wps","start_onbd_scan","onbd_start","trigger_scan","start_scan","get_onboard","get_wps"]:
    run("try:%s" % m, "ubus call gl-mesh %s 2>&1 | head -6" % m)

# The 1905 security objects now number 3 (Device.1/2/3) -> confirm which is 193 and its state
run("sec1", "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.1.IEEE1905Security' 2>&1 | head -8")
run("sec2", "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.2.IEEE1905Security' 2>&1 | head -8")
run("sec3", "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security' 2>&1 | head -8")
run("secBase", "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.IEEE1905Security' 2>&1 | head -12")

b.close()
