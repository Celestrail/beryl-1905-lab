"""Add the PC Nokia beacon entry to 193's beacon table via its add CGI, verify it lands,
then read 193's reaction (beacon_detail for ALCLB2PC0001, root_info, isOnline).
Reversible: mesh_web_app.cgi?del. Try a couple of field-name shapes, verify by re-read."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
SERIAL = "ALCLB2PC0001"
PCM = "MAC_29"

def fresh():
    for _ in range(4):
        n = Beacon2("192.168.8.193","admin",P)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

def beacons():
    n = fresh()
    if not n:
        return None
    try:
        ms = n.get("mesh_status_web_app.cgi")
        det = ms.get("beacon_detail") or []
        ent = (ms.get("beaconEntries") or [{}])[0]
        return det, ent.get("BeaconNumberofEntries")
    except Exception as ex:
        print("beacon read ERR", str(ex)[:60]); return None

det, cnt = beacons()
print("BEFORE: entries=%s" % cnt)
print("  detail:", json.dumps(det))

def try_add(shape):
    n = fresh()
    if not n:
        return "no-session"
    fields = "csrf_token=%s&" % n.token + "&".join("%s=%s" % (k,v) for k,v in shape.items())
    try:
        r = n.s.post(n.base + "/mesh_web_app.cgi?add", data=fields, timeout=15)
        return r.text.strip()[:200]
    except Exception as ex:
        return "ERR " + str(ex)[:60]

# candidate field shapes (from JS: serialNumber / SerialNumber; mac / MACAddress)
shapes = [
    {"serialNumber": SERIAL, "macAddress": PCM},
    {"serialNumber": SERIAL, "mac": PCM},
    {"SerialNumber": SERIAL, "MACAddress": PCM},
    {"serialNumber": SERIAL, "MACAddress": PCM},
    {"serial": SERIAL, "mac": PCM},
]
added = False
for i, sh in enumerate(shapes):
    res = try_add(sh)
    time.sleep(4)
    det2, cnt2 = beacons()
    has_pc = det2 and any(e.get("SerialNumber") == SERIAL for e in det2)
    print("\ntry #%d %s -> %s | entries now=%s pcInTable=%s" % (i+1, sh, res, cnt2, has_pc))
    if has_pc:
        added = True
        break

print("\n=== 193 reaction (after add) ===")
det, cnt = beacons()
n = fresh()
root = None
if n:
    try:
        ms = n.get("mesh_status_web_app.cgi")
        root = ms.get("root_info")
    except Exception:
        pass
print("entries:", cnt, "| added:", added)
for e in (det or []):
    print("  beacon:", json.dumps(e))
print("root_info:", json.dumps(root))
if det:
    pc = [e for e in det if e.get("SerialNumber")==SERIAL]
    print("PC entry state:", json.dumps(pc) if pc else "(not in table)")
print("DONE")


