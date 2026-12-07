"""Re-parse pc_capture.pcap as RAW bytes: find 89-3A (1905) frames, dump MACs+payload,
scan all frames for ALCL/serial-like strings."""
import os, sys, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.utils import PcapReader

path = os.path.join(os.getcwd(), "pc_capture.pcap")
frames = []
for f in PcapReader(path):
    frames.append(bytes(f))
print("frames:", len(frames))

def macs(raw):
    # Npcap raw capture: L2 begins at offset 0 (no extra header observed; verify via ethertype plausibility)
    if len(raw) < 14:
        return None
    dst = raw[0:6]; src = raw[6:12]; et = int.from_bytes(raw[12:14], "big")
    return dst, src, et

n893 = 0; macs_seen = set(); samples = []
alc = set()
for raw in frames:
    m = macs(raw)
    if not m:
        continue
    dst, src, et = m
    if et == 0x893a:
        n893 += 1
        macs_seen.add(src)
        if n893 <= 24:
            ph = raw[14:14+64]
            samples.append((n893, src, dst, ph))
    for m2 in re.findall(rb"ALCL[A-Za-z0-9]{4,16}", raw):
        alc.add(m2.decode())
    for m2 in re.findall(rb"ALCL[A-Za-z0-9]{4,24}", raw):
        alc.add(m2.decode())

print("1905 frames:", n893, "| source MACs:", sorted(macs_seen))
print("\n==== 1905 samples (hex + ascii) ====")
for i, src, dst, ph in samples:
    print("%d  src %s dst %s" % (i, ":".join("%02x" % b for b in src), ":".join("%02x" % b for b in dst)))
    print("   " + ph.hex(" "))
    print("   " + "".join(chr(b) if 32 <= b < 127 else "." for b in ph))
print("\nALCL strings found:", sorted(alc) or "(none)")
print("DONE")
