"""Confirm the PC is on Beryl's br-lan as a flat peer (195 = neighbour, not upstream),
and that 195/Beryl 1905 traffic is actually on this segment - before the reference fire."""
import os, subprocess, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
os.environ["PATH"] = r"C:\Program Files\Npcap\W64;" + os.environ.get("PATH", "")
from scapy.all import conf, sniff
from scapy.layers.l2 import Ether

print("== PC Ethernet 4 address + gateway ==")
out = subprocess.run(["ipconfig", "/all"], capture_output=True, text=True).stdout
grab = []
capture = False
for line in out.splitlines():
    s = line.strip()
    if s.startswith("Ethernet 4"):
        capture = True; grab.append(s); continue
    if capture:
        if s.startswith("Ethernet") or s.startswith("Wi-Fi"):
            if s.startswith("Ethernet 4"): pass
            else: capture = False
            continue
        if s == "":
            capture = False; continue
        grab.append(s)
for g in grab:
    if "IPv4" in g or "Gateway" in g or "Subnet" in g or "Default" in g:
        print("  ", g)

names = list(conf.ifaces)
guid = next((n for n in names if conf.ifaces[n].name == "Ethernet 4"), None)
iobj = conf.ifaces[guid]
print("iface:", iobj.name, "| link:", getattr(iobj, "link", "?"), "| MAC:", getattr(iobj, "mac", "?"))

print("\n== 20s 1905 baseline on this segment (who's talking) ==")
pk = sniff(iface=iobj.name, timeout=20, count=5000)
def h(m): return m.lower()
MBERYL = "MAC_09"; M195 = "MAC_24"; M193 = "MAC_17"
cnt = {MBERYL: 0, M195: 0, M193: 0}
bybert = by195 = 0
for p in pk:
    r = bytes(p)
    if len(r) < 16: continue
    et = r[12:14].hex()
    src = p[Ether].src.lower()
    is1905 = (et == "893a")
    if is1905 and src in cnt:
        cnt[src] += 1
    if src == MBERYL and is1905: bybert += 1
    if src == M195 and is1905: by195 += 1
    # also count L2 frames (ARP/NDP) showing 195 as a neighbour
tot_ar = sum(1 for p in pk if len(bytes(p))>16 and bytes(p)[12:14].hex()=="0806"
             and p[Ether].src.lower() in (M195, MBERYL))
print("1905 frames by src:  Beryl=%d  195=%d  193=%d" % (cnt[MBERYL], cnt[M195], cnt[M193]))
print("ARP frames from Beryl/195 (neighbour proof):", tot_ar)

ok = (cnt[M195] > 0 or bybert > 0)
print("\n=== VERDICT ===")
if cnt[M195] > 0:
    print("195 is a NEIGHBOUR on this segment (its 1905 traffic visible) - CORRECT for the reference fire.")
elif bybert > 0:
    print("Beryl 1905 visible, 195 not - 195 may be quiet now; still the right segment.")
else:
    print("No Beryl/195 1905 traffic - STILL the wrong segment. PC not on Beryl br-lan as a peer.")
print("DONE")

