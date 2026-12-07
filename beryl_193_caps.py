"""Live (UI is up at 18.1 now): read 193's capabilities (is deepFactory available?), its BSGS
provisioning, and confirm Beryl is mid-onboarding. Decides whether 'repoint off itself' has a
real user-side writer on THIS boot."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.18.1"
n = Beacon2(HOST, "admin", PASS)
if not n.login():
    print("login FAILED", n.login())
    sys.exit(1)

# 1) capabilities: which reset/factory buttons are actually available right now
cap = n.get("capabilities_status_web_app.cgi")
def find(o, key, out=None):
    if out is None: out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k.lower() == key.lower(): out.append((k, v))
            find(v, key, out)
    elif isinstance(o, list):
        for it in o: find(it, key, out)
    return out

for field in ["deepFactoryReset", "factoryDefaultButton", "rebootButton", "deviceInfoDetails"]:
    hits = find(cap, field)
    for k, v in hits:
        sv = json.dumps(v) if not isinstance(v, str) else v
        print("cap %-20s = %s" % (field, sv[:200]))
    if not hits:
        print("cap %-20s = (not in dump)" % field)

# 2) BSGS / operator provisioning fields
dev = n.get("device_status_web_app.cgi?getroot")
for f in ["g_operatorId", "operator", "g_has_xlink_sync_switch", "g_has_bridge_wan_set"]:
    if f in json.dumps(dev, default=str):
        pass
mesh = n.get("mesh_status_web_app.cgi")
print("\n=== 193 live BSGS/mesh provisioning ===")
print("is_rgwSerialNo:", json.dumps(mesh.get("is_rgwSerialNo")))
print("root_info:", json.dumps(mesh.get("root_info")))
print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))

# 3) does 193 expose ANY write endpoint for the rgw serial / bsgs pointer?
caps_all = json.dumps(cap, default=str)
import re
print("\n=== cgi endpoints that could SET root/rgw/bsgs (from capabilities) ===")
for m in sorted(set(re.findall(r'"([a-z_0-9]+_web_app\.cgi[^"]*|restore_web_app\.cgi\?[^"]*)"', caps_all))):
    if re.search(r"set|add|do_|restore|mode|root|rgw|bsgs|serial|onboard|join|client|bridge", m, re.I):
        print("  ", m)
print("DONE")

