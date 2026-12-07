"""DEMOTe 193 off self-ROOT so Beryl can snatch it.
Steps (each verified against mesh_status):
 1) snapshot current is_rgwSerialNo / root_info / beacon table
 2) delete 193's own serial ALCLB2B28282 from its root-gateway list (mesh_web_app.cgi?del - authorized CGI)
 3) add a RANDOM foreign beacon target: ALCLB2PC0001 -> Beryl's 1905 MAC MAC_27
    (so 193 chases a foreign root on Beryl's segment instead of being root)
 4) reboot 193 (reboot_web_app.cgi) so root-election re-runs WITHOUT self
 5) report; B-side watch (beryl_snatch_watch2.py) catches 193's 0x0007 -> Beryl 0x0008 -> adoption
"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

SELF_SRN = "ALCLB2B28282"
PC_SRN   = "ALCLB2PC0001"
BERYL_1905_MAC = "MAC_27"

n = Beacon2("192.168.8.193", "admin", P)
if not n.login():
    print("193 .193 login FAILED"); sys.exit(1)

def status():
    try:
        return n.get("mesh_status_web_app.cgi")
    except Exception as ex:
        return {"_err": str(ex)[:60]}

st = status()
print("=== BEFORE ===")
print("is_rgwSerialNo:", json.dumps(st.get("is_rgwSerialNo")))
print("root_info:", json.dumps(st.get("root_info")))
print("beacon_detail:", json.dumps(st.get("beacon_detail")))

def del_try(label, body):
    try:
        r = n.s.post(n.base + "/mesh_web_app.cgi?del",
                     data="csrf_token=%s&%s" % (n.token, body), timeout=20)
        print("DEL [%s] -> %s : %s" % (label, r.status_code, r.text.strip()[:140]))
        time.sleep(3)
        st2 = status()
        rgw = json.dumps(st2.get("is_rgwSerialNo"))
        root = json.dumps(st2.get("root_info"))
        print("   after: is_rgw=%s root=%s" % (rgw, root))
        return SELF_SRN not in rgw, st2
    except Exception as ex:
        print("DEL [%s] ERR %s" % (label, str(ex)[:70]))
        return False, status()

shapes = [
    ("act=del&BeaconSrn=%s" % SELF_SRN, "BeaconSrn form"),
    ("BeaconSrn=%s" % SELF_SRN, "BeaconSrn only"),
    ("act=del&SerialNumber=%s&MACAddress=MAC_17" % SELF_SRN, "SerialNumber+MAC"),
    ("SerialNumber=%s" % SELF_SRN, "SerialNumber only"),
    ("act=delBeacon&BeaconSrn=%s&BeaconMac=MAC_17" % SELF_SRN, "DelBeacon zerotouch-style"),
]
gone = False
for body, label in shapes:
    gone, st = del_try(label, body)
    if gone:
        print("SELF-ROOT SERIAL REMOVED via [%s]" % label)
        break
if not gone:
    print("NOTE: self serial still present - self root may be operator-locked even via del")

# step 3: point root target at a RANDOM beacon (PC-forge serial) with Beryl's 1905 MAC
try:
    r = n.s.post(n.base + "/mesh_web_app.cgi?add",
                 data="csrf_token=%s&SerialNumber=%s&MACAddress=%s" % (n.token, PC_SRN, BERYL_1905_MAC),
                 timeout=20)
    print("ADD random-beacon target -> %s : %s" % (r.status_code, r.text.strip()[:140]))
except Exception as ex:
    print("ADD ERR", str(ex)[:70])
time.sleep(2)
st3 = status()
print("beacon_detail now:", json.dumps(st3.get("beacon_detail")))

# step 4: reboot so election re-runs without self
try:
    r = n.s.get("reboot_web_app.cgi")
    print("REBOOT -> %s : %s" % (r.status_code, r.text.strip()[:120]))
except Exception as ex:
    print("REBOOT ERR", str(ex)[:70])
print("\n193 rebooting - B-side watch should now catch its 0x0007 search. DONE")



