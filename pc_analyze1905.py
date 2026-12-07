"""Re-parse pc_capture.pcap: 1905 frames + serial-ish strings (offline, no recapture)."""
import os, sys, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.utils import rdpcap
pkts = rdpcap(os.path.join(os.getcwd(), "pc_capture.pcap"))
print("total frames:", len(pkts))
n893 = 0
macs = set()
hits = []
alc = set()
for p in pkts:
    raw = bytes(p)
    # Ethernet 89-3A
    if p.type == 0x893a:
        n893 += 1
        src, dst = p.src, p.dst
        macs.add(src)
        ph = bytes(p.payload)[:64]
        hits.append((n893, src, dst, ph.hex(" ")))
        for m2 in re.findall(rb"ALCL[A-Za-z0-9]{4,16}", raw):
            alc.add(m2.decode())
        for m2 in re.findall(rb"[A-Za-z][A-Za-z0-9]{11,15}", raw):
            s = m2.decode()
            if not any(c in s for c in "pcapWi-FiNPFNPfscapy"):
                alc.add("ALCLLIKE:" + s)
print("1905 frames:", n893, "| src macs:", sorted(macs))
print("\n==== first 20 1905 frames ====")
for i, src, dst, hx in hits[:20]:
    print("%d  %-18s -> %-18s %s" % (i, src, dst, hx[:96]))
    print("    " + "".join(chr(b) if 32 <= b < 127 else "." for b in bytes.fromhex(hx.replace(" ", ""))))
print("\nserial-ish strings:", sorted(alc)[:40] or "(none)")
# also: which MACs are Beryl/195/193/PC for cross-check
print("\nDONE")
