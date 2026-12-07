"""Wide PC capture: ANY frame touching 193's MACs (MAC_17/:65) in src or dst,
any ethertype - to identify what 193's UI 'searching on ethernet' actually transmits.
60s. Also per-ethertype summary."""
import os, sys, re, subprocess
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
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
    if any(i.startswith("192.168.8.") for i in ips) or any(i.startswith("192.168.18.") for i in ips):
        target = name; break
if not target:
    print("no Beryl-LAN adapter:", list(adapters.items())); sys.exit(0)
print("using adapter:", target, adapters.get(target))

from scapy.all import conf, sniff
names = list(conf.ifaces.keys())
tl = target.lower()
match = None
for n in names:
    i = conf.ifaces[n]
    if getattr(i, "name", "").lower() == tl:
        match = n; break
if not match:
    for n in names:
        if str(getattr(conf.ifaces[n], "ip","")).startswith("192.168.18"):
            match = n; break
print("matched scapy iface:", match, conf.ifaces[match].name if match else "")
print("scapy iface:", match)
pkts = sniff(iface=match, timeout=60, store=True)
print("total frames:", len(pkts))

h161 = "ac8fa9fa8261".encode()
h165 = "ac8fa9fa8265".encode()
ET = {0x893a:"1905/BSGS", 0x0800:"IPv4", 0x86dd:"IPv6", 0x0806:"ARP", 0x88cc:"LLDP", 0x8899:"PAE", 0x8100:"VLAN"}
hits = 0; etypes = {}
for p in pkts:
    raw = bytes(p)
    if len(raw) < 14:
        continue
    if h161 in raw or h165 in raw:
        hits += 1
        et = int.from_bytes(raw[12:14], "big")
        etypes[et] = etypes.get(et, 0) + 1
        src = ":".join("%02x" % b for b in raw[6:12])
        dst = ":".join("%02x" % b for b in raw[0:6])
        body = raw[14:14+32]
        tag = ET.get(et, "0x%04x" % et)
        if hits <= 40:
            print("%-8s %-18s -> %-18s %s | %s" % (tag, src, dst,
                  body.hex(" ")[:48],
                  "".join(chr(b) if 32<=b<127 else "." for b in body[:24])))
print("\ntotal frames w/ 193 MACs:", hits)
print("by ethertype:", {ET.get(k,"0x%04x"%k): v for k, v in sorted(etypes.items())})
print("DONE")

