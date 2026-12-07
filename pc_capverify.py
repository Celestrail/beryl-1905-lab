"""Verify Npcap raw capability + capture 193's 1905/BSGS frames on Ethernet 4 (cable into 193).
Env fixes + iface detection + 30s sniff + annotated dump. Bounded.
"""
import os, sys, struct, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
for p in [r"C:\Npcap\Npcap\W64", r"C:\Program Files\Npcap\W64", r"C:\Npcap\W64",
          r"C:\Program Files\Npcap\W64"]:
    os.environ["PATH"] = p + ";" + os.environ.get("PATH", "")

# locate npcap dll for the record
found = [p for p in [r"C:\Npcap\Npcap\W64\npcap.dll", r"C:\Program Files\Npcap\W64\npcap.dll",
                     r"C:\Npcap\W64\npcap.dll", r"C:\Program Files\Npcap\W64\npcap.dll"]
         if os.path.exists(p)]
print("npcap dll:", found or "NOT FOUND - install may have failed")
if not found:
    sys.exit("ABORT: no npcap.dll")

import scapy
from scapy.all import conf, Ether, sendp, sniff
from scapy.utils import wrpcap
print("scapy", scapy.__version__)

# enumerate + pick the Ethernet-4 / I219 interface
names = [i.name for i in conf.ifaces]
print("scapy ifaces:", names)
tf = None
for i in conf.ifaces:
    d = i.description or ""
    if "I219" in d or ("Ethernet 4" in i.name):
        tf = i.name
        break
if tf is None:
    # fallback: any non-wifi up interface
    for i in conf.ifaces:
        low = (i.name + (i.description or "")).lower()
        if "wi-fi" not in low and "wifi" not in low and "loopback" not in low and "virtual" not in low:
            tf = i.name
            break
print("target iface:", tf)
if tf is None:
    sys.exit("no suitable interface")

pcm = conf.getmac(tf)
print("PC MAC on", tf, ":", pcm)

# quick raw send test (harmless: one broadcast ARP-ish null)
try:
    sendp(Ether(src=pcm, dst="MAC_33") / Raw(b"\x00" * 4), iface=tf, verbose=False)
    print("RAW SEND OK")
except Exception as e:
    print("RAW SEND FAILED:", str(e)[:120])

# capture 1905 on 193's segment
print("\n=== capturing 1905/BSGS for 30s ===")
ts = datetime.datetime.now().strftime("%H%M%S")
outfile = os.path.join(os.getcwd(), "out", "pc193_%s.pcap" % ts)
os.makedirs(os.path.dirname(outfile), exist_ok=True)
pkts = sniff(iface=tf, timeout=30, count=800,
             filter="ether proto 0x893a or ether host MAC_03 or ether host MAC_02",
             offline=False)
print("captured", len(pkts), "frames ->", outfile)
if pkts:
    wrpcap(outfile, pkts)

def p1905(p):
    rawp = bytes(p); et = rawp[12:14].hex()
    if et not in ("893a",):
        return None
    body = rawp[14:]
    if len(body) < 8:
        return None
    ver = body[0]; mt = struct.unpack(">H", body[1:3])[0]
    mid = struct.unpack(">H", body[3:5])[0]; fid = body[5]
    return dict(src=p[Ether].src, dst=p[Ether].dst, mt=mt,
                mtname={0:"TOPO_DISCOVERY",1:"TOPO_NOTIF",2:"TOPO_QUERY",3:"TOPO_RESP",
                         4:"VENDOR",5:"LINKM_Q",6:"LINKM_R",7:"APCFG_SEARCH",8:"APCFG_RESP",
                         16383:"UNASSOC_LINKM_Q"}.get(mt,"0x%x"%mt),
                mid=mid, fid=fid, payload=body[6:], full=rawp)

seen = {}
interesting = []
for p in pkts:
    i = p1905(p)
    if not i:
        continue
    key = (i["src"], i["mtname"], i["mt"])
    seen[key] = seen.get(key, 0) + 1
    if i["mt"] == 4 or i["src"].lower().startswith("ac:8f") or b"BSGS" in i["payload"] or b"ALCL" in i["payload"]:
        interesting.append(i)

print("\n=== 1905 traffic on PC segment (src, type) -> count ===")
for k, v in sorted(seen.items()):
    print("   ", k, v)

print("\n=== frames of interest (VENDOR / 193-src / BSGS/ALCL markers) ===")
for i in interesting[:12]:
    print("   src=%s dst=%s %s fid=%d" % (i["src"], i["dst"], i["mtname"], i["fid"]))
    print("      ", " ".join("%02x" % b for b in i["full"][14:14+min(72, len(i['full'])-14)]))
    for marker in [b"BSGS", b"ALCL", b"bsgs", b"alcl"]:
        if marker in i["payload"]:
            print("        ^^ contains", marker.decode())
if not interesting:
    print("   (none - no 1905 or vendor frames on this segment in 30s; 193 may be silent L2 bridge)")
print("DONE")

