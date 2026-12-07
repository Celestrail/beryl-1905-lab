"""Corrected PC root-declaration: beacon that CLAIMS ALCLB2PC0001 as its own serial
(replacing 193's root-claim element), from the PC's I219-V MAC. Then watch 193:
 - PC entry state (NotDetected -> Detected / isOnline 1)
 - root_info (did 193 drop self-ROOT / point at PC?)
 - 193's own next beacon (does it now list the PC as root?)
30 bursts x 2s spacing, UI check each round."""
import os, sys, re, time, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sendp, Ether, Raw
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

# 193's exact 77-byte beacon (from capture)
base = bytearray(bytes.fromhex(
 "00000004551900c00b0036e030050100304418a98601" +
 "030c414c434c4232423238323832" +          # 01 03 0c + ALCLB2B28282 (root claim)
 "010c414c434c4232413535393334" +          # 01 0c + ALCLB2A55934 (195)
 "000c414c434c4232504330303031" +          # 00 0c + ALCLB2PC0001 (PC)
 "00010006b28f a9fa8261000000".replace(" ","")))
assert len(base) == 77, len(base)

PC  = "ALCLB2PC0001"
SELF= "ALCLB2B28282"
i_root = base.find(SELF.encode())
# replace root-claim serial (bytes 24..36 region: 12-byte serial after "01 03 0c")
start = i_root
base[start:start+12] = PC.encode()
# mark PC entry status 00 -> 01 (the '00 0c PC' element: status byte 2 before serial)
i_pc = base.find(PC.encode())  # now TWO occurrences (root claim + table entry)
# the table entry is the LATER one (00 0c prefix); find occurrence #2
i_pc2 = base.find(PC.encode(), i_root+12)
assert i_pc2 > 0
base[i_pc2-2] = 0x01
# rotate the 4-byte counter like the native frames do
import random
base[21:25] = bytes([random.randint(0,255) for _ in range(4)])
print("forged PC-claim beacon: 77 bytes")
print("root-claim now:", base[start:start+12].decode())
print(hexstr := bytes(base).hex())

names = list(conf.ifaces.keys())
pick = next((n for n in names if str(getattr(conf.ifaces[n],"name",""))=="Ethernet 4"), None)
if not pick:
    pick = next((n for n in names if str(getattr(conf.ifaces[n],"ip","")).startswith("192.168.18")), None)
print("iface:", pick, conf.ifaces[pick].name if pick else "?")
if not pick:
    sys.exit(0)

pkt = Ether(dst="MAC_03", src="MAC_29", type=0x893a) / Raw(load=bytes(base))

def q193():
    for _ in range(3):
        n = Beacon2("192.168.8.193","admin",P)
        try:
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                det = ms.get("beacon_detail") or []
                pc = [e for e in det if e.get("SerialNumber")==PC]
                return pc, ms.get("root_info"), (ms.get("beaconEntries") or [{}])[0].get("BeaconNumberofEntries")
        except Exception:
            time.sleep(3)
    return None, None, None

changed = False
for rnd in range(12):
    for _ in range(3):
        sendp(pkt, iface=pick)
        time.sleep(1.0)
    time.sleep(2)
    pc, root, ent = q193()
    state = "?"
    if pc:
        st = pc[0]
        state = "%s online=%s bh=%s" % (st.get("OnboardStatus"), st.get("isOnline"), st.get("BackhaulStatus"))
        rootchanged = json.dumps(root) and "MAC_17" not in json.dumps(root)
        print("[round %d] PC entry: %s | root_info: %s | entries=%s" % (rnd, state, json.dumps(root), ent))
        if st.get("isOnline") in ("1",1) or rootchanged:
            print("\n>>> 193 REACTED: %s" % ("root switched" if rootchanged else "PC detected"))
            changed = True
            break
    else:
        print("[round %d] 193 UI unreachable this tick" % rnd)
    time.sleep(3)
print("REACTED:", changed)
print("DONE")


