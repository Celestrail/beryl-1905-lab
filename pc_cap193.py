"""Focused PC capture: confirm 193's LIVE 1905 search frames reach the PC via Beryl's
Wi-Fi relay (193 is on wired LAN). Flag frames from 193 MAC (MAC_17/:65)
and show their 1905 message types. 45s.

1905.1 msg type is the 16-bit big-endian field at payload offset 2:
  0x0000 TOPOLOGY_DISCOVERY  0x0002 QUERY  0x0003 RESPONSE
  0x0007 AP_AUTOCONFIG_SEARCH  0x0008 AP_AUTOCONFIG_RESP  0x0004 VENDOR
"""
import os, sys, re, time, subprocess
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")

# locate the PC adapter that's on Beryl's LAN (192.168.8.x)
out = subprocess.run("ipconfig /all", capture_output=True, text=True).stdout
adapters = {}; cur = None
for line in out.splitlines():
    m = re.match(r"^(?:Ethernet adapter|.*? adapter) (.+):", line.strip())
    if m:
        cur = m.group(1).strip(); adapters[cur] = []; continue
    if cur:
        mm = re.search(r"(?<!\d)(\d+\.\d+\.\d+\.\d+)(?!\d)", line)
        if mm and re.search(r"(IP Address|IPv4)", line):
            adapters[cur].append(mm.group(1))
target = None
for name, ips in adapters.items():
    ip8 = [i for i in ips if i.startswith("192.168.8.")]
    if ip8:
        target = name; print("Beryl-LAN adapter:", name, ips); break
if not target and "Wi-Fi 2" in adapters and any(i.startswith("192.168.8.") for i in adapters["Wi-Fi 2"]):
    target = "Wi-Fi 2"; print("using Wi-Fi 2", adapters[target])
if not target:
    print("no 192.168.8.x adapter; all:", list(adapters.items())); sys.exit(0)

from scapy.all import conf, sniff
names = list(conf.ifaces.keys())
target = target.lower()
match = next((n for n in names if n.lower()==target), next((n for n in names if target in n.lower()), None))
if match is None:
    for n in names:
        if str(getattr(conf.ifaces[n], "ip", "")).startswith("192.168.8"):
            match = n; break
print("scapy iface:", match)
if not match:
    sys.exit(0)

print("capturing 45s for 89-3A (1905) frames...")
pkts = sniff(iface=match, timeout=45, store=True)
# filter 89-3A in Python on raw bytes (raw Npcap frames lack .type)
n9 = []
for p in pkts:
    raw = bytes(p)
    if len(raw) >= 14:
        et = int.from_bytes(raw[12:14], "big")
        if et == 0x893a:
            n9.append(p)
pkts = n9
print("1905 frames captured:", len(pkts))

TYPE = {0x0000:"TOPOLOGY_DISCOVERY",0x0002:"TOPOLOGY_QUERY",0x0003:"TOPOLOGY_RESPONSE",
        0x0004:"VENDOR",0x0007:"AP_AUTOCONFIG_SEARCH",0x0008:"AP_AUTOCONFIG_RESP",0x0009:"CLIENT_CAP_QUERY"}
srcs = {}; h193 = 0
for p in pkts:
    rawp = bytes(p)
    src = ":".join("%02x" % b for b in rawp[6:12])
    dst = ":".join("%02x" % b for b in rawp[0:6])
    ph = rawp[14:]
    mtype = int.from_bytes(ph[2:4],"big") if len(ph) >= 4 else 0
    srcs[src] = srcs.get(src, 0) + 1
    if "ac:8f:a9" in src.lower():
        h193 += 1
        tname = TYPE.get(mtype, "0x%04x" % mtype)
        print("  >> 193 frame: %s  %-22s  payload: %s" % (src, tname, ph[:24].hex(" ")))
        print("     ascii: " + "".join(chr(b) if 32<=b<127 else "." for b in ph[:48]))

print("\n1905 source-MAC summary:")
for s in sorted(srcs):
    tag = ""
    if "e0:1f:2b" in s.lower(): tag = " (195)"
    if "ac:8f:a9" in s.lower(): tag = " (193)"
    if "94:83:c4" in s.lower(): tag = " (Beryl)"
    print("  %-18s %4d  %s" % (s, srcs[s], tag))
print("\n193 frames total:", h193)
print("DONE")

