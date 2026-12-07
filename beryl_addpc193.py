"""Add the PC-spoofed beacon (ALCLB2PC0001) to 193's list via the UI-verified writer
POST /mesh_web_app.cgi?add &SerialNumber=... at 28.1. Then verify beacon_detail shows it,
and the app's 'Looking for your device' poll against 28.1 should now return found."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2

PC = "ALCLB2PC0001"
n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
print("login 28.1:", "OK" if n.login() else "FAIL")
if n.login():
    print("[CODE] POST 28.1 /mesh_web_app.cgi?add | body: csrf_token=***&SerialNumber=" + PC)
    try:
        r = n.s.post("https://192.168.28.1/mesh_web_app.cgi?add",
                     data="csrf_token=%s&SerialNumber=%s" % (n.token, PC), timeout=45)
        print("   -> %d %s" % (r.status_code, r.text.strip()[:200]))
    except Exception as e:
        print("   err (conn drop = applying?):", str(e)[:120])
    time.sleep(25)
    n2 = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
    if n2.login():
        ms = n2.get("mesh_status_web_app.cgi")
        bd = ms.get("beacon_detail") or []
        print("beacon_detail NOW:", json.dumps(bd)[:500])
        print("PC0001 in list:", any("ALCLB2PC0001" in json.dumps(x) for x in bd))
    else:
        print("UI down post-add (mid-change)")
print("DONE")

