"""Extract 193's REAL 1905 root/vendor frames from the saved pcap (offline, no new capture).
Per source-MAC: distinct mtypes + full hex payload of every VENDOR(0x0004) / TOPOLOGY(0x0000/0x0001)
frame, flagging OUI ac:8f:a9 (beacon) and any BSGS/Nokia markers. This gives the exact bytes to forge.
"""
import os, struct, glob
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
os.environ["PATH"] = r"C:\Program Files\Npcap\W64;" + os.environ.get("PATH", "")
from scapy.all import rdpcap, Ether

# newest pcap
cands = sorted(glob.glob(os.path.join(os.getcwd(), "out", "pc193_*.pcap")))
if not cands:
    print("no pc193 pcap saved yet"); raise SystemExit
pcap = cands[-1]
print("parsing", pcap)
pkts = rdpcap(pcap)
print("total frames:", len(pkts))

MT = {0:"TOPO_DISC",1:"TOPO_NOTIF",2:"TOPO_QUERY",3:"TOPO_RESP",4:"VENDOR",
      5:"LINKM_Q",6:"LINKM_R",7:"APCFG_SRCH",8:"APCFG_RESP",16383:"UNASSOC_LM"}

by_src = {}
vendor_frames = []
for p in pkts:
    r = bytes(p)
    if len(r) < 16 or r[12:14].hex() != "893a":
        continue
    body = r[14:]
    if len(body) < 8:
        continue
    ver = body[0]; mt = struct.unpack(">H", body[1:3])[0]
    mid = struct.unpack(">H", body[3:5])[0]; fid = body[5]; fl = body[6]
    payload = body[7:]
    src = p[Ether].src; dst = p[Ether].dst
    by_src.setdefault(src, {}).setdefault(MT.get(mt, "0x%x"%mt), 0)
    by_src[src][MT.get(mt, "0x%x"%mt)] += 1
    # flag frames carrying the beacon OUI (ac 8f a9) or BSGS marker anywhere in payload
    if src.lower().startswith("ac:8f") or b"\xac\x8f" in payload or b"BSGS" in payload or b"ALCL" in payload:
        vendor_frames.append((src, dst, MT.get(mt,"0x%x"%mt), fid, fl, payload))

print("\n=== 1905 mtype counts by source MAC ===")
for src, m in by_src.items():
    print("  %s : %s" % (src, m))

print("\n=== VENDOR / topology / BSGS-marker frames from 193 (full payload) ===")
for src, dst, mtn, fid, fl, pl in vendor_frames[:15]:
    print("  src=%s dst=%s %s fid=%d flags=0x%02x" % (src, dst, mtn, fid, fl))
    print("   ", " ".join("%02x"%b for b in pl[:48]))
    for mk in [b"\xac\x8f", b"BSGS", b"ALCL", b"bsgs", b"\x0b\x01\x97"]:
        if mk in pl:
            print("     ^ marker:", mk)

# specifically: is there a frame that announces ac:8f:a9 OUI as a GATEWAY/ROOT role?
print("\n=== frames embedding OUI ac:8f:a9 (the beacon/Nokia root claim) ===")
n=0
for p in pkts:
    r=bytes(p)
    if r[12:14].hex()!="893a": continue
    if b"\xac\x8f" in r[14:]:
        src=p[Ether].src; dst=p[Ether].dst; pl=r[14:]
        print("  src=%s dst=%s" % (src,dst))
        print("   ", " ".join("%02x"%b for b in pl[:64]))
        n+=1
        if n>=8: break
if n==0:
    print("  (none — OUI ac:8f:a9 not embedded in a 1905 vendor body here; the root-claim may be in the")
    print("   topology TLVs. 193's root claim = it lists itself+195 as the mesh, not a Nokia OUI field.)")
print("DONE")
