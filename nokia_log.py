"""Full vlog + firmware/upgrade/TR-069 history from Beacon 2 (193)."""
import os, sys, json, re
sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2

b = Beacon2("192.168.8.193", "admin", os.environ["NOKIA_PASS"])
b.login()
r = b.get("log_status_web_app.cgi?vlog_glb")
raw = r.get("_raw") if isinstance(r, dict) else str(r)
print("vlog chars:", len(raw))
open("beacon193_vlog.txt", "w", encoding="utf-8").write(raw)

lines = raw.split("\r\n")
print("lines:", len(lines))
print("\n=== lines mentioning fw/upgrade/tr069/acsb/image/flash/ota ===")
pat = re.compile(r"upgrad|firmware|tr069|acsb|acs|image|flash|ota|download|version", re.I)
for ln in lines:
    if pat.search(ln):
        print("  ", ln[:220])

print("\n=== first 30 lines (head) ===")
for ln in lines[:30]:
    print("  ", ln[:200])
