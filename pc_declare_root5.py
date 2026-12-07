"""PC-as-uplink root declaration, round 2:
 - rotate the 4-byte BSGS binding field per burst (native frames rotate: 44 18 a9 86...)
 - blast from Ethernet 4 (18.x uplink segment), src MAC_29, 89-3a mcast
 - simultaneously capture the cable: verify OUR beacons arrived + watch 193's own beacon
   (PC-entry status byte) and any new 1905 types (0x0007) from 193
 - finally read 193 UI (PC entry state, root_info, BackhaulStatus)"""
import os, sys, time, json, random, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sendp, sniff, Ether, Raw
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

# 193's captured 77-byte beacon; PC claims root; binding field 30:34 rotates
base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
assert len(base) == 77
assert base[24:36] == b"ALCLB2B28282"
assert base[52:64] == b"ALCLB2PC0001"
base[24:36] = b"ALCLB2PC0001"   # PC claims root
base[50]     = 0x01            # PC table entry: detected
base[68:74]  = bytes.fromhex("e454e86a410e")

names = list(conf.ifaces.keys())
pick = next((n for n in names if str(getattr(conf.ifaces[n],"name","")) == "Ethernet 4"), None)
if not pick:
    pick = next((n for n in names if str(getattr(conf.ifaces[n],"ip","")).startswith("192.168.18")), None)
print("iface:", pick, conf.ifaces[pick].name if pick else "?")
if not pick:
    sys.exit(0)

stop = {"cap": False}
cap = {"pkts": []}
def capture():
    cap["pkts"] = sniff(iface=pick, timeout=55, store=True)
t = threading.Thread(target=capture); t.start()

# blast 55s: 2 beacons/sec. 193's binding field is constant across its own frames
# (only the mid rotates), so keep the cloned header intact; no counter rotation.
for sec in range(55):
    for _ in range(2):
        pkt = Ether(dst="MAC_03", src="MAC_29", type=0x893a) / Raw(load=bytes(base))
        sendp(pkt, iface=pick)
    if sec % 10 == 9:
        print("burst %ds out" % (sec+1))
time.sleep(1)
t.join()
pkts = cap["pkts"]
print("captured:", len(pkts))

ours = 0; theirs = []; theirtypes = {}
for p in pkts:
    raw = bytes(p)
    if len(raw) < 14:
        continue
    et = int.from_bytes(raw[12:14], "big")
    if et != 0x893a:
        continue
    src = raw[6:12]
    if src == bytes.fromhex("e454e86a410e"):
        ours += 1
    elif src == bytes.fromhex("ac8fa9fa8261"):
        body = raw[14:]
        mtype = int.from_bytes(body[2:4], "big") if len(body) > 4 else 0
        theirtypes[mtype] = theirtypes.get(mtype, 0) + 1
        if mtype == 0x0004 and len(body) == 77:
            theirs.append(body)
print("OUR beacons on wire: %d (delivery %s)" % (ours, "CONFIRMED" if ours else "FAILED - PC frames not on cable"))
print("193 1905 types:", {("0x%04x" % k): v for k, v in sorted(theirtypes.items())})
if theirs:
    last = theirs[-1]
    pc_i = last.find(b"ALCLB2PC0001")
    root_i = last.find(b"ALCLB2B28282")
    print("193 LAST beacon: root-claim serial still B28282:", root_i >= 0,
          "| PC entry status byte:", ("0x%02x" % last[pc_i-2]) if pc_i >= 0 else "absent")
    print("193 last beacon hex:", last.hex(" "))
# watch for 193 switching its OWN root claim to PC serial
pcroot = [b2 for b2 in theirs if b2.find(b"ALCLB2PC0001", 24, 36) == 24]
print("193 beacons claiming PC-as-root:", len(pcroot))

def q193():
    for _ in range(3):
        n = Beacon2("192.168.8.193", "admin", P)
        try:
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                det = ms.get("beacon_detail") or []
                pc = [e for e in det if e.get("SerialNumber") == "ALCLB2PC0001"]
                return pc, ms.get("root_info")
        except Exception:
            time.sleep(3)
    return None, None
pc, root = q193()
print("\n193 UI: PC entry:", json.dumps(pc) if pc else "?", "| root:", json.dumps(root))
print("DONE")


