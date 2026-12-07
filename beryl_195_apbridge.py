"""Demote 195 @18.1 (OOB, factory pw) to AP_Bridge so its OOB port (PC Ethernet 4) bridges into
Beryl br-lan -> PC gets an 8.x IP from Beryl DHCP -> Beryl reachable over ethernet.
Proven 195 payload: POST whw_beacon_mode_app_web_app.cgi csrf_token=<t>&act=setWorkMode&brEnable=1
(expect 200 {"result":0} then commit-reboot ~45-90s; 18.1 disappears = AP_Bridge in effect).
Note: AP_Bridge disables 195's i1905 joiner side - fine for now; goal is Beryl wire access
for the 4.11.2-op flash (flash changes everything; re-reset 195 post-flash for the adopt)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
import socket
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__"); HOST="192.168.18.1"; SRN="ALCLB2A55934"

def oob_up():
    try:
        s=socket.create_connection((HOST,443),4); s.close(); return True
    except Exception: return False

w = Beacon2(HOST, "admin", PW); d = w.login()
if not (isinstance(d,dict) and "sid" in d):
    print("18.1 login FAILED:", str(d)[:120]); sys.exit(1)
chk = w.get("login_app.cgi?chk")
wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
print("pre: serial=%s onboard=%s workMode=%s" % (chk.get("gwsnum"), chk.get("onboard"), wm.get("workMode")))
if wm.get("workMode") == "AP_Bridge":
    print("ALREADY AP_Bridge - skip demote; 18.1 OOB should be gone soon/already; proceed to PC IP switch"); sys.exit(0)
rr = w.s.post("https://%s/whw_beacon_mode_app_web_app.cgi" % HOST,
              data="csrf_token=%s&act=setWorkMode&brEnable=1" % w.token, timeout=20, allow_redirects=False)
print("demote ->", rr.status_code, rr.text.strip()[:120])
if rr.status_code != 200 or '"result":0' not in rr.text:
    print("demote REJECTED - abort (195 still OOB-ROOT)"); sys.exit(1)

print("waiting for 195 commit-reboot (18.1 disappears => AP_Bridge bridging, ~45-120s) ...")
gone = False
for i in range(24):
    time.sleep(5)
    if not oob_up():
        gone = True
        print("18.1 down at +%ds (OGB OOB subnet gone - AP_Bridge bridging)" % (5*(i+1)))
        break
if not gone:
    print("18.1 STILL UP after 120s - demote may not have committed; check workMode next cycle")
# confirm 195 gone from OOB and fronthail/bridge behavior: PC side will show as new 8.x
print("OGB-DISAPPEARED=%s" % gone)
print("NEXT: switch PC Ethernet 4 to DHCP -> Beryl 8.x -> SSH Beryl -> resume flash")

