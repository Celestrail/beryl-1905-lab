"""Compact: 12s NOKIA-PC01 BSGS mini-blast on Wi-Fi 2, count delivery,
then re-read 193 PC-entry state + Beryl i1905d re 193. Answers the one
open question: did our frames reach the segment at all?
"""
import os, sys, time, json, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
from scapy.all import conf, sendp, sniff, Ether, Raw

WIFI2 = "MAC_22"
PC_SRN = "ALCLB2PC0001"
names = list(conf.ifaces.keys())
pick = next((g for g in names if str(getattr(conf.ifaces[g], "ip", "")).startswith("192.168.8.2")), None)
print("blast iface:", conf.ifaces[pick].name if pick else "NONE")

base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
base[24:36] = PC_SRN.encode()
base[50]    = 0x01
base[68:74] = bytes.fromhex("bcfd0c4f241e")

cap = {"pkts": []}
def capture():
    cap["pkts"] = sniff(iface=pick, timeout=16, store=True)
t = threading.Thread(target=capture); t.start()
for sec in range(12):
    for _ in range(2):
        sendp(Ether(dst="MAC_03", src=WIFI2, type=0x893a) / Raw(load=bytes(base)), iface=pick)
    time.sleep(1)
time.sleep(1); t.join()
ours = sum(1 for p in cap["pkts"] if len(bytes(p)) > 12
           and int.from_bytes(bytes(p)[12:14], "big") == 0x893a
           and bytes(p)[6:12] == bytes.fromhex("bcfd0c4f241e"))
print("OUR 893a on wire: %d frames (delivery %s)" % (ours, "CONFIRMED" if ours else "FAILED"))

# 193 state now
n = Beacon2("192.168.8.193", "admin", P)
if n.login():
    st = n.get("mesh_status_web_app.cgi")
    print("193 is_rgw:", json.dumps(st.get("is_rgwSerialNo")))
    print("193 root_info:", json.dumps(st.get("root_info")))
    for e in (st.get("beacon_detail") or []):
        if e.get("SerialNumber") == PC_SRN:
            print("193 PC entry:", json.dumps(e))
b = BerylSSH()
rc, o, e = b.run("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -4", 20)
print("Beryl i1905d re 193:", (o or "").strip() or "(still none)")
rc, o, e = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -o 'Agents connected[^}]*'", 20)
print("Beryl:", (o or "").strip())
print("DONE")


