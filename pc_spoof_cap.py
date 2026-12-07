"""Phase 1 of beacon spoofing: full-frame capture on Ethernet4 (Beryl br-lan wire).
Store complete 89-3A frames (raw incl. bytes 14-24) + i1905/WSC multicast frames, classify by src.
Output: capture_beacon_frames.json = {mac: [full hex frames]}, so the spoofer replays byte-exact."""
import os, sys, json, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, Ether

def find_if(guid):
    for k in conf.ifaces.keys():
        if guid in k.upper():
            return k
    return None

IF_ETH4 = find_if("3B1A51C4")
print("Ethernet4 iface:", IF_ETH4)
if not IF_ETH4:
    sys.exit("iface not found")

CAP = {}          # mac -> list of distinct full-frame hex (capped 4 per src)
COUNTS = {}
MCAST = []        # (dst, src, hex) for i1905/WSC
SEEN = set()

def on_pkt(pkt):
    if Ether not in pkt:
        return
    e = pkt[Ether]
    et, sm, dm = e.type, e.src.lower(), e.dst.lower()
    raw = bytes(pkt)
    i1905m = dm in ("MAC_03", "MAC_01", "MAC_02")
    if et == 0x893A or i1905m:
        COUNTS[sm] = COUNTS.get(sm, 0) + 1
        if et == 0x893A and dm == "MAC_33" and not i1905m:
            key = (sm, len(raw))
            bucket = CAP.setdefault(sm, [])
            if len(bucket) < 4:
                hx = raw.hex()
                if hx not in [f for f in bucket]:
                    bucket.append(hx)
        elif i1905m:
            hx = raw.hex()
            if hx not in SEEN and len(MCAST) < 24:
                SEEN.add(hx)
                MCAST.append([dm, sm, len(raw), hx])

stop = {"t": time.time() + 25}
def sniff_loop():
    while time.time() < stop["t"]:
        try:
            from scapy.all import sniff
            sniff(iface=IF_ETH4, timeout=20, prn=on_pkt, store=1)
        except Exception as e:
            print("sniff err", str(e)[:60])

t = threading.Thread(target=sniff_loop, daemon=True)
t.start()
t.join()

print("\n== 89-3A source counts ==", COUNTS)
for sm, frames in CAP.items():
    print("\n== full 89-3A frames from %s ==" % sm)
    for hx in frames:
        b = bytes.fromhex(hx)
        print("  dst=%s src=%s len=%d" % (b[0:6].hex(":"), b[6:12].hex(":"), len(b)))
        print("  hdr  : %s" % b[:24].hex())
        print("  p14-24: %s" % b[14:24].hex())
        print("  tail : %s" % b[24:72].hex())

print("\n== i1905/WSC multicast frames: %d ==" % len(MCAST))
for dm, sm, ln, hx in MCAST[:10]:
    print("  dst=%s src=%s len=%d head=%s" % (dm, sm, ln, hx[28:96]))

out = {"893a_by_src": CAP, "i1905_mcast": MCAST, "counts": COUNTS}
with open(os.path.join(os.getcwd(), "capture_beacon_frames.json"), "w") as f:
    json.dump(out, f, indent=1)
print("\nsaved capture_beacon_frames.json")

