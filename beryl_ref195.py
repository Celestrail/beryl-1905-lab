"""(1) enumerate act= / onboarding cgis in live chunks; (2) read 195's adopted root_info as reference."""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

# --- 1) act= values + onboarding-related cgis in the UI chunks ---
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
acts = set()
cgis = set()
for f in glob.glob(os.path.join(base, "*.js")):
    src = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'act=([A-Za-z]+)', src):
        acts.add(m.group(1))
    for m in re.finditer(r'"((?:onboard|Onboard|join|root|ntwtopo|whw_beacon)[a-z_]*web_app\.cgi[^"]*)"', src):
        cgis.add(m.group(1))
    for m in re.finditer(r'([a-z_]*onboard[a-z_]*\.(?:cgi|js))', src, re.I):
        cgis.add(m.group(1))
print("act= values:", sorted(acts))
print("onboard/join/root cgis:", sorted(cgis)[:20])

# --- 2) 195's adopted reference state ---
for host in ["192.168.8.195"]:
    print("\n=== %s (adopted 195) ===" % host)
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            st = n.get("mesh_status_web_app.cgi")
            print("root_info:", st.get("root_info"))
            print("beacon_detail:", st.get("beacon_detail"))
        else:
            print("mgmt up, admin login FAILED")
    except Exception as ex:
        print("unreachable:", str(ex)[:90])
print("DONE")

