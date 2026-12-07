"""PC declares itself a Nokia root (ALCLB2PC0001) on the 18.x cable, by cloning 193's
exact 77-byte BSGS beacon frame and flipping the PC entry's status 00->01 (online).
PC's I219-V MAC (MAC_29) is the natural src when sent on Ethernet 4.
Watch 193's reaction: PC entry isOnline/OnboardStatus, root_info, any join/topology.
NOTE: this is a diagnostic of 193's BSGS engine; it does NOT put 193 into Beryl's mesh."""
import os, sys, re, time, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sniff, Ether, Raw, sendp
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

# 193's exact 77-byte VENDOR beacon frame (from the capture), PC entry status flipped 00->01
# 193's exact 77-byte VENDOR beacon frame (from the capture). Structure: ...[status][0c][12B serial]...
# PC entry ALCLB2PC0001 has status byte = 00 (not-detected); flip it to 01 (online) so the PC
# declares itself a detected root. Sent on Ethernet 4 -> src MAC = PC's I219-V (MAC_29).
raw = bytes.fromhex(
 "00000004551900c00b0036e030050100" +
 "304418a98601030c414c434c42324232" +
 "38323832010c414c434c423241353539" +
 "3334000c414c434c4232504330303031" +
 "00010006b28fa9fa8261000000")
assert len(raw) == 77, "beacon payload must be 77 bytes, got %d" % len(raw)
PC = bytes("ALCLB2PC0001", "ascii")
i = raw.find(PC)
assert i > 0, "PC serial not found in beacon"
# [status][0c][serial]: status is 2 bytes before the 12-byte serial
status_off = i - 2
raw = bytearray(raw)
assert raw[status_off + 1] == 0x0c, "byte before PC serial should be 0c (length), got 0x%02x" % raw[status_off + 1]
raw = bytearray(raw)
raw[status_off] = 0x01
print("forged beacon payload: %d bytes, PC-entry status now 0x%02x" % (len(raw), raw[status_off]))

# pick Ethernet 4 (18.x cable)
names = list(conf.ifaces.keys())
pick = None
for n in names:
    if str(getattr(conf.ifaces[n], "name","")) == "Ethernet 4":
        pick = n; break
if not pick:
    for n in names:
        if str(getattr(conf.ifaces[n], "ip","")).startswith("192.168.18"):
            pick = n; break
print("iface:", pick, conf.ifaces[pick].name if pick else "", "| PC src MAC will be its real HW MAC")
if not pick:
    sys.exit(0)

pkt = Ether(dst="MAC_03", src="MAC_29", type=0x893a) / Raw(load=bytes(raw))

def q193():
    for _ in range(3):
        n = Beacon2("192.168.8.193","admin",P)
        try:
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                det = ms.get("beacon_detail") or []
                pc = [e for e in det if e.get("SerialNumber")=="ALCLB2PC0001"]
                root = ms.get("root_info")
                return pc, root, ms.get("beaconEntries")
        except Exception:
            time.sleep(3)
    return None, None, None

for i in range(10):
    for _ in range(3):
        sendp(pkt, iface=pick)  # src MAC = MAC_29 (PC I219-V)
        time.sleep(1.0)
    time.sleep(2)
    pc, root, ent = q193()
    if pc:
        print("[%d] PC entry: %s" % (i, json.dumps(pc[0])))
        print("     root_info:", json.dumps(root))
        print("     entries:", json.dumps(ent))
        if pc[0].get("isOnline") in ("1",1) or (root and "MAC_17" not in json.dumps(root)):
            print("\n>>> 193 REACTED - PC detected / root changed")
            break
    else:
        print("[%d] 193 UI unreachable this tick" % i)
    time.sleep(3)
print("DONE")


