"""Diagnostic + capture on the 18.x cable: dump every scapy iface (key/.name/.ips),
pick the one with IP 192.168.18.3 (PC's I219-V Ethernet 4), capture 60s, flag ANY frame
containing 193's MACs (MAC_17/:65) src or dst, any ethertype - identify the
BSGS beacon format 193 actually sends."""
import os, sys, re, subprocess
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sniff

print("==== scapy iface inventory ====")
pick = None
for n in list(conf.ifaces.keys()):
    i = conf.ifaces[n]
    nm = getattr(i, "name", "")
    ips = getattr(i, "ip", "")
    print("  key=%s  name=%r  ip=%r" % (n, nm, str(ips)[:60]))
    if str(ips).startswith("192.168.18"):
        pick = n
if pick is None:
    for n in list(conf.ifaces.keys()):
        if str(getattr(conf.ifaces[n], "name", "")).lower() == "ethernet 4":
            pick = n; break
if pick is None:
    print("NO 18.x iface found - cannot capture the cable"); sys.exit(0)
print("PICKED:", pick, conf.ifaces[pick].name)

pkts = sniff(iface=pick, timeout=60, store=True)
print("total frames:", len(pkts))
h1 = b"\xac\x8f\xa9\xfa\x82\x61"; h5 = b"\xac\x8f\xa9\xfa\x82\x65"
ET = {0x893a:"1905/BSGS", 0x0800:"IPv4", 0x86dd:"IPv6", 0x0806:"ARP", 0x88cc:"LLDP"}
hits = 0; etypes = {}
for p in pkts:
    raw = bytes(p)
    if len(raw) < 14:
        continue
    if h1 in raw or h5 in raw:
        hits += 1
        et = int.from_bytes(raw[12:14], "big")
        etypes[et] = etypes.get(et, 0) + 1
        if hits <= 30:
            src = ":".join("%02x" % b for b in raw[6:12])
            dst = ":".join("%02x" % b for b in raw[0:6])
            body = raw[14:14+40]
            print("%-8s %-18s -> %-18s %s" % (ET.get(et, "0x%04x" % et), src, dst, body.hex(" ")[:64]))
            print("        " + "".join(chr(b) if 32 <= b < 127 else "." for b in body[:32]))
print("\nframes touching 193 MACs:", hits, "| by ethertype:",
      {ET.get(k, "0x%04x" % k): v for k, v in sorted(etypes.items())})
print("DONE")

