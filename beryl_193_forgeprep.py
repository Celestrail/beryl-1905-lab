"""Prep for PC-forged Nokia root experiment:
 1) 193's main.js: learn exact mesh/badge 'add' CGI params (mesh_web_app.cgi?add / set_mesh_info)
 2) 193's current beacon table (beaconEntries, beacon_detail) - to add a new entry cleanly
 3) confirm BSGS OUI on the wire (from our earlier 1905 capture: 0b:01:97 + 01:00:06)
 4) decide the forged ID (ALCL serial + PC MAC)
"""
import os, sys, json, re, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    for _ in range(3):
        n = Beacon2("192.168.8.193","admin",P)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

# 1) JS: the 'add beacon' call site
n = fresh()
js = None
for _ in range(5):
    try:
        r = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
        if r.status_code == 200:
            js = r.text; break
    except Exception:
        time.sleep(4); n = fresh()
if js:
    print("==== mesh 'add' call sites in 193 main.js ====")
    for pat in [r"mesh_web_app\.cgi\?add", r"set_mesh_info", r"delete_mesh_ap_info", r"beaconEntries",
                r"SerialNumber", r"BeaconNumberofEntries"]:
        hits = 0
        for m in re.finditer(pat, js, re.I):
            i = m.start()
            print("  [%s] ...%s..." % (pat[:24], js[max(0,i-200):i+200].replace("\n"," ")[:420]))
            hits += 1
            if hits >= 2: break
        if hits == 0:
            print("  (%s: no hit)" % pat[:24])
    # find the object shape sent on add: look for 'serialNumber'/'mac' field names near mesh add
    print("\n  === candidate add-payload field names ===")
    for f in re.findall(r"['\"]([a-zA-Z_]*[Ss]erial[a-zA-Z_]*)['\"]", js):
        print("   serial-field:", f)
    for f in re.findall(r"['\"]([a-zA-Z_]*[Mm]ac[a-zA-Z_]{0,6})['\"]", js):
        print("   mac-field:", f)
else:
    print("main.js not fetched")

# 2) current beacon table
n = fresh()
if n:
    ms = n.get("mesh_status_web_app.cgi")
    print("\n==== 193 beacon table (current) ====")
    print("beaconEntries:", json.dumps(ms.get("beaconEntries")))
    print("beacon_detail:", json.dumps(ms.get("beacon_detail"), indent=1))
    print("workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    # probe the add CGI with no params to see its expected fields (error text)
    try:
        r = n.s.post(n.base + "/mesh_web_app.cgi?add", data="csrf_token=%s" % n.token, timeout=15)
        print("\nadd-CGI no-param -> HTTP %s : %s" % (r.status_code, r.text.strip()[:300]))
    except Exception as ex:
        print("add probe ERR", str(ex)[:60])
print("\n==== BSGS OUI seen on wire (from 195 capture) ====")
print("  0b:01:97 (Nokia/ALU BSGS vendor OUI, carried Beryl MAC 94:83:c4)")
print("  01:00:06 (other vendor element)")
print("\n==== FORGED PC ROOT ID (proposed) ====")
print("  serial: ALCLB2PC0001  (ALCL + B2 + PC0001 = 12 chars, alphanumeric)")
print("  MAC:    MAC_29  (PC's I219-V / 18.x uplink port - 193 sees it here)")
print("DONE")


