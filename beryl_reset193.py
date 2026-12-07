"""PHASE 2: back up 193's config (read-only), then issue remote factory reset.
   Destructive on 193 only. 195 confirmed independent (Beryl-direct uplink).
   Reversible: Beryl re-provisions 193 as a 'Jim' AP agent after reset.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2  # noqa

DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "beryl_onbd")
os.makedirs(DEST, exist_ok=True)

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.8.193", "admin", PASS)
n.login()
print("login 193:", "OK sid=%s" % (n.sid[:8] if n.sid else "FAIL"))
if not n.sid:
    sys.exit("cannot login to 193")

# 1) read-only config backup of everything that matters
backup = {}
for label, ep in [
    ("workMode", "whw_beacon_mode_app_status_web_app.cgi?getWorkMode"),
    ("router_info", "main_web_app.cgi"),
    ("wan_glb_status", "wan_config_glb_status_web_app.cgi"),
    ("mesh_status", "mesh_status_web_app.cgi"),
    ("home_network", "device_home_network_status_web_app.cgi"),
    ("lan_ipv4", "lan_ipv4_status_web_app.cgi"),
    ("wlan_config", "wlan_config_status_web_app.cgi"),
    ("check_expire", "check_expire_web_app.cgi"),
]:
    try:
        backup[label] = n.get(ep)
    except Exception as e:  # noqa: BLE001
        backup[label] = {"_error": str(e)}

with open(os.path.join(DEST, "193_pre_reset_backup.json"), "w", encoding="utf-8") as fh:
    json.dump(backup, fh, indent=1, ensure_ascii=False)
print("backup saved -> out/beryl_onbd/193_pre_reset_backup.json (%d keys)" % len(backup))
print("workMode:", backup.get("workMode"))
print("mesh root:", json.dumps(backup.get("mesh_status", {}).get("root_info"))[:200])

# 2) PLAIN factory reset: restore_web_app.cgi?restore_glb (POST csrf_token). Connection will drop on reboot.
print("\n=== issuing PLAIN factory reset on 193 (restore_web_app.cgi?restore_glb, POST_CSRF) ===")
try:
    r = n.get("restore_web_app.cgi?restore_glb")
    print("reset response:", json.dumps(r)[:400])
except Exception as e:  # noqa: BLE001
    print("reset request:", type(e).__name__, str(e)[:200], "(expected: connection drops as 193 reboots)")

print("\n193 will now reboot and wipe. Wait ~90-150s, then run beryl_monitor193.py.")

