"""Transmit 89-3A 'beacon detected' frames on the 28.x NIC so 193 (root @ 28.1) detects
ALCLB2PC0001 as a live beacon -> app's 'Looking for your device' poll flips off NotDetected.
Keeps 193 (ALCLB2B28282) as root; declares PC as a 3rd beacon (flag + PC MAC MAC_22)."""
import os, sys, time, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sendp, Ether, Raw

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

# base 77-byte frame (from 193's captured beacon), PC serial slot pre-filled
b = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
assert len(b) == 77, len(b)
# keep root = 193 (do NOT change b[24:36]); declare PC detected + PC MAC
b[50] = 0x01                                   # PC flag -> detected
b[68:74] = bytes.fromhex("bcfd0c4f241e")       # PC beacon MAC (MAC_22)
payload = bytes(b)
print("PC-join 89-3A payload (root stays 193):", payload.hex(" "))

# pick the 28.x NIC
pick = None
for n in conf.ifaces:
    ip = str(getattr(conf.ifaces[n], "ip", "") or "")
    if ip.startswith("192.168.28"):
        pick = n; break
if not pick:
    for n in conf.ifaces:
        if str(getattr(conf.ifaces[n], "name", "")).lower() == "ethernet 4":
            pick = n; break
print("iface:", pick, "src=", conf.ifaces[pick].mac if pick else "?",
      "ip=", conf.ifaces[pick].ip if pick else "?")
if not pick:
    sys.exit("no 28.x / Ethernet4 iface")

srcmac = conf.ifaces[pick].mac
pkt = Ether(dst="MAC_03", src=srcmac, type=0x893a) / Raw(load=payload)

def q193():
    sys.path.insert(0, os.getcwd())
    from nokia_beacon2 import Beacon2
    n = Beacon2("192.168.28.1", "admin", P)
    if n.login():
        ms = n.get("mesh_status_web_app.cgi")
        det = ms.get("beacon_detail") or []
        pc = [e for e in det if e.get("SerialNumber") == "ALCLB2PC0001"]
        return (pc[0] if pc else None)
    return None

for rnd in range(12):
    for _ in range(4):
        sendp(pkt, iface=pick, verbose=0)
        time.sleep(0.8)
    time.sleep(2.5)
    pc = q193()
    st = pc or {}
    print("[round %d] PC0001 online=%s status=%s mac=%s" % (
        rnd, st.get("isOnline"), st.get("OnboardStatus"), st.get("MACAddress")))
    if st.get("isOnline") in ("1", 1) or (st.get("OnboardStatus") not in (None, "NotDetected")):
        print("\n>>> 193 now lists PC0001 as %s -> app poll should advance" % st.get("OnboardStatus"))
        break
print("DONE")


