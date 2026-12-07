"""Reboot 193 (reboot_system CGI, UI-verified) in AP_Bridge state, then monitor Beryl-side enrollment."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

# pre-state
n = Beacon2("192.168.8.193", "admin", PASS)
pre = "FAIL"
if n.login():
    try:
        pre = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    except Exception:
        pre = "up"
print("workMode pre-reboot:", pre)

# reboot (UI: POST /reboot_system cgi, POST_CSRF_NULL = csrf token only)
try:
    r = n.s.post("https://192.168.8.193/reboot_web_app.cgi", data="csrf_token=%s" % n.token, timeout=20)
    print("reboot_system:", r.status_code, r.text[:150])
except Exception as ex:
    print("reboot via .cgi failed:", str(ex)[:120])
    try:
        r = n.s.post("https://192.168.8.193/reboot_system.cgi", data="csrf_token=%s" % n.token, timeout=20)
        print("reboot_system fallback:", r.status_code, r.text[:150])
    except Exception as ex2:
        print("reboot fallback also failed:", str(ex2)[:100])

print("waiting 90s for reboot...")
time.sleep(90)

# post-state: 193 UI back?
try:
    n2 = Beacon2("192.168.8.193", "admin", PASS)
    if n2.login():
        wm = n2.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        st = n2.get("mesh_status_web_app.cgi")
        print("post-reboot workMode:", wm)
        print("post-reboot root_info:", st.get("root_info"))
    else:
        print("UI up, admin login FAILED after reboot")
except Exception as ex:
    print("post-reboot UI unreachable:", str(ex)[:80])

print("\n=== Beryl side ===")
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9'", timeout=25)
print(out.strip() or "(193 block missing)")
rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -3", timeout=15)
print("dhcp:", out.strip() or "(none)")
b.close()
print("DONE")

