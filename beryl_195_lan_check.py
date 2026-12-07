"""195 now reachable on Beryl LAN at 192.168.8.195. Full state check + prep for demote.
[1] login (__PSK_CANDIDATE__, else report fail)
[2] chk / workMode / root_info / beacon_detail / zerotouch status
[3] is its i1905 agent alive? (mesh_status or onboard flags)
[4] if OOB/ROOT: fire the recovered demote payload: POST whw_beacon_mode_app_web_app.cgi
    body csrf_token=<tok>&act=setWorkMode&brEnable=1   (the exact 193-success shape)
[5] re-read workMode to confirm flip to bridge/beacon mode"""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
w = Beacon2("192.168.8.195", "admin", PW)
d = w.login()
ok = isinstance(d, dict) and "sid" in d
print("login @8.195:", "OK sid=%s" % (d.get("sid", "")[:16]) if ok else "FAILED %s" % str(d)[:160])
if not ok:
    sys.exit(0)
print("serial/chk:", json.dumps(w.get("login_app.cgi?chk"))[:300])
wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
print("workMode:", json.dumps(wm))
ms = w.get("mesh_status_web_app.cgi")
print("root_info:", json.dumps(ms.get("root_info"))[:400])
print("beacon_detail:", json.dumps(ms.get("beacon_detail"))[:300])
print("onbd/onboard fields:", {k: v for k, v in ms.items() if "board" in k.lower() or "mode" in k.lower() or "onbd" in k.lower()})
try:
    zt = w.get("whw_zerotouchonb_status_app.cgi")
    print("zerotouch:", json.dumps(zt)[:300])
except Exception as e:
    print("zerotouch:", str(e)[:90])

# decide: demote only if not already a joiner
wmv = str(wm.get("workMode", "")).upper()
if wmv in ("RGW", "ROOT", "AP") or "ROOT" in json.dumps(ms.get("root_info")).upper():
    print(">>> still root/RGW -> firing demote (act=setWorkMode&brEnable=1)")
    r = w.s.post(w.base + "/whw_beacon_mode_app_web_app.cgi",
                 data=("csrf_token=%s&act=setWorkMode&brEnable=1" % w.token), timeout=20)
    print("demote response: %d %s" % (r.status_code, r.text.strip()[:200]))
    time.sleep(5)
    print("workMode now:", json.dumps(w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")))
else:
    print("\n>>> workMode already", wmv, "- no demote needed")
print("DONE")

