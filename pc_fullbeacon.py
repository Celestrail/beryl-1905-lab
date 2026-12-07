"""Full-length dump of 193's BSGS beacon frames on Ethernet 4 (18.x cable):
every 0x893a frame, complete body hex+ascii, plus any IPv4/ARP with ALCL strings."""
import os, sys, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sniff

names = list(conf.ifaces.keys())
pick = None
for n in names:
    if str(getattr(conf.ifaces[n], "name", "")) == "Ethernet 4":
        pick = n; break
if not pick:
    for n in names:
        if str(getattr(conf.ifaces[n], "ip", "")).startswith("192.168.18"):
            pick = n; break
print("iface:", pick, conf.ifaces[pick].name if pick else "")
if not pick:
    sys.exit(0)

pkts = sniff(iface=pick, timeout=45, store=True)
print("total:", len(pkts))
seen = 0
for p in pkts:
    raw = bytes(p)
    if len(raw) < 14:
        continue
    et = int.from_bytes(raw[12:14], "big")
    if et != 0x893a:
        continue
    seen += 1
    src = ":".join("%02x" % b for b in raw[6:12])
    dst = ":".join("%02x" % b for b in raw[0:6])
    body = raw[14:]
    print("\n-- 893a #%d  %s -> %s  (body %d bytes)" % (seen, src, dst, len(body)))
    print("HEX  ", body.hex(" "))
    print("ASCII " + "".join(chr(b) if 32 <= b < 127 else "." for b in body))
    if seen >= 8:
        break
# also any frame containing ALCL that is NOT 893a
print("\n==== non-893a ALCL frames ====")
c = 0
for p in pkts:
    raw = bytes(p)
    if b"ALCL" in raw and len(raw) >= 14 and int.from_bytes(raw[12:14], "big") != 0x893a:
        et = int.from_bytes(raw[12:14], "big")
        print("ethertype 0x%04x : %s" % (et, raw[14:14+48].hex(" ")))
        c += 1
        if c >= 6:
            break
if c == 0:
    print("(none - BSGS all rides 89-3a)")
print("DONE")
