"""Delivery verdict + Beryl-side facts (fixed SSH lines).
1) 20s BSGS blast from Wi-Fi 2 WHILE capturing the same iface:
   count OUR frames (bcfd0c4f241e) vs 193's (ac8fa9fa8261) vs 195's (e01f2bd1b381)
2) Beryl: i1905d 193-evidence (tail, no awk), swconfig presence,
   port-isolation config, 0x0007 source uniq
3) I219-V link state (is it cabled / to 18.3?)
"""
import os, sys, time, json, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sendp, sniff, Ether, Raw
from beryl_ssh import BerylSSH

WIFI2 = "MAC_22"
names = list(conf.ifaces.keys())
pick = next((g for g in names if str(getattr(conf.ifaces[g], "ip", "")).startswith("192.168.8.2")), None)
i219 = next((g for g in names if str(getattr(conf.ifaces[g], "ip", "")).startswith("192.168.18.3")), None)
print("blast iface:", conf.ifaces[pick].name if pick else "NONE")
print("I219-V:", conf.ifaces[i219].name if i219 else "?", "ip:", str(getattr(conf.ifaces[i219], "ip", "")) if i219 else "?")

base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
base[24:36] = b"ALCLB2PC0001"; base[50] = 0x01; base[68:74] = bytes.fromhex("bcfd0c4f241e")

cap = {"pkts": []}
def capture():
    cap["pkts"] = sniff(iface=pick, timeout=24, store=True)
ct = threading.Thread(target=capture, daemon=True); ct.start()

n = 0
for sec in range(20):
    for _ in range(3):
        sendp(Ether(dst="MAC_03", src=WIFI2, type=0x893a) / Raw(load=bytes(base)), iface=pick)
        n += 1
    time.sleep(1)
time.sleep(2); ct.join(timeout=6)

ours = theirs193 = theirs195 = 0
for p in cap["pkts"]:
    raw = bytes(p)
    if len(raw) < 14 or raw[12:14] != b"\x89\x3a":
        continue
    src = raw[6:12].hex()
    if src == "bcfd0c4f241e": ours += 1
    elif src == "ac8fa9fa8261": theirs193 += 1
    elif src == "e01f2bd1b381": theirs195 += 1
print("\nSENT from Wi-Fi 2: %d frames" % n)
print("captured OUR frames on segment: %d  ->  delivery %s" %
      (ours, "CONFIRMED (br-lan sees them)" if ours else "FAILED - Beryl is eating our 89-3a on the Wi-Fi port"))
print("193 893a frames: %d | 195 893a frames: %d" % (theirs193, theirs195))

b = BerylSSH()
def r1(c, t=25):
    rc, o, e = b.run(c, t); return (o or "").strip()
print("\n=== Beryl i1905d re 193 (tail) ===")
print(r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -4") or "(NONE - 193 has never emitted 1905 to Beryl)")
print("\n=== Beryl 0x0007 search sources (who's onboarding) ===")
print(r1("grep -a '0x0007' /var/log/i1905d.log 2>/dev/null | grep -o 'src: [0-9a-f:]*' | sort | uniq -c"))
print("\n=== Beryl swconfig (port isolation capable?) ===")
print(r1("swconfig show 2>&1 | head -12") or "(no swconfig)")
print("=== backhaul port isolation in UCI/i1905d cfg ===")
print(r1("uci show 2>/dev/null | grep -iE 'port_isolation|backhaul' | head -8"))
print("\nDONE")

