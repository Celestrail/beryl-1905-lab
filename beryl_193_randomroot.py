"""Execute 'change root to a RANDOM beacon' cleanly:
 1) add a NEW random ALCL beacon serial (not already in the table) - try JSON + form + zerotouch
    shapes on mesh_web_app.cgi?add, VERIFYING persistence after each (re-read beacon_detail).
 2) once it persists, proper reboot (full URL) so root-election re-runs off-self.
 3) report whether 193 is now off self-root -> B-side watch catches its 0x0007.
"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

SELF = "ALCLB2B28282"          # 193's own serial (self-root)
RND  = "ALCLB2X9F3D1"          # a fresh RANDOM beacon serial (not in table)
BERYL = "MAC_27"   # Beryl's 1905 MAC (target for the beacon entry)

n = Beacon2("192.168.8.193", "admin", P)
if not n.login():
    print("193 .193 login FAILED"); sys.exit(1)

def table():
    try:
        return n.get("mesh_status_web_app.cgi")
    except Exception as ex:
        return {"_err": str(ex)[:50]}

st = table()
cur = [b.get("SerialNumber") for b in (st.get("beacon_detail") or [])]
print("current beacon table serials:", cur)
print("is_rgwSerialNo:", json.dumps(st.get("is_rgwSerialNo")))

def persisted():
    t = table()
    for b in (t.get("beacon_detail") or []):
        if b.get("SerialNumber") == RND:
            return b.get("MACAddress"), b.get("OnboardStatus")
    return None, None

# candidate add bodies: JSON (POST_CSRF style) + form + zerotouch. Verify after each.
cands = [
    ("JSON Camel",  {"Content-Type":"application/json"}, json.dumps({"SerialNumber": RND, "MACAddress": BERYL})),
    ("JSON lower",  {"Content-Type":"application/json"}, json.dumps({"serialNumber": RND, "macAddress": BERYL})),
    ("JSON wrapped",{"Content-Type":"application/json"}, json.dumps({"beacon_detail":[{"SerialNumber":RND,"MACAddress":BERYL}]})),
    ("form BeaconSrn", {}, "BeaconSrn=%s&BeaconMac=%s" % (RND, BERYL)),
    ("form SerialNum", {}, "SerialNumber=%s&MACAddress=%s" % (RND, BERYL)),
]
ok = False
for label, hdrs, body in cands:
    try:
        h = dict(n.s.headers or {})
        for k,v in hdrs.items(): h[k]=v
        r = n.s.post(n.base + "/mesh_web_app.cgi?add", data=body, headers=h, timeout=20)
        mac, stt = persisted()
        print("ADD [%s] -> HTTP %s (%s) | persisted? MAC=%s status=%s"
              % (label, r.status_code, r.text.strip()[:40], mac, stt))
        if mac and mac.lower() != "MAC_45":
            ok = True
            break
    except Exception as ex:
        print("ADD [%s] ERR %s" % (label, str(ex)[:60]))
    time.sleep(2)

if not ok:
    # try zerotouch AddBeacon (the app's real root-change) - may 403 but record
    try:
        r = n.s.post(n.base + "/whw_zerotouchonb_app.cgi",
                     data="csrf_token=%s&act=AddBeacon&BeaconSrn=%s" % (n.token, RND), timeout=20)
        print("zerotouch AddBeacon %s -> %s : %s" % (RND, r.status_code, r.text.strip()[:80]))
        time.sleep(2)
        print("  table now:", json.dumps(table().get("beacon_detail")))
    except Exception as ex:
        print("zerotouch ERR", str(ex)[:60])
    print("\nRANDOM-BEACON ADD did NOT persist via any writer - reboot anyway to re-run election.")
else:
    print("\nRANDOM beacon %s PERSISTED (MAC=%s) - rebooting to re-elect off self." % (RND, mac))

# proper reboot (full URL - the bug last time)
try:
    r = n.s.get(n.base + "/reboot_web_app.cgi", timeout=25)
    print("REBOOT -> %s : %s" % (r.status_code, r.text.strip()[:120]))
except Exception as ex:
    print("REBOOT ERR", str(ex)[:70])
print("\n193 rebooting. B-side watch (beryl_snatch_watch2.py) should catch its 0x0007. DONE")


