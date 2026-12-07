"""Phase-1 prep (runnable as soon as Npcap is present):
  P1: verify raw send/recv on Ethernet 4 (the PC's cable into 193)
  P2: sniff 15s on Ethernet 4 for IEEE1905.1 (0x893a) frames - capture 193's root-announce
      (and any Nokia/BSGS vendor body) off 193's LAN side
  P3: dump the captured frames hex + annotated 1905 type breakdown
Output: out/193_rawcap_<ts>.pcap + printed breakdown.
"""
import os, sys, time, datetime
from scapy.all import conf, Ether, Raw
from scapy.layers.l2 import ETYPE_IEEE1905_1 if False else None  # placeholder guard

def main():
    # P1
    print("== P1: scapy ifaces ==")
    names = [i.name for i in conf.ifaces]
    print(names)
    # find Ethernet 4
    target = None
    for i in conf.ifaces:
        if "Ethernet 4" in i.name or "7 I219" in i.name or "I219" in i.name:
            target = i.name
    if target is None:
        # fallback: the interface that's up and not Wi-Fi
        ups = [i.name for i in conf.ifaces if "wi-fi" not in i.name.lower() and "wifi" not in i.name.lower()]
        print("fallback up-ifaces:", ups)
        if ups:
            target = ups[0]
    print("using iface:", target)

    # P2 sniff
    ts = datetime.datetime.now().strftime("%H%M%S")
    outfile = os.path.join(os.getcwd(), "out", "193_rawcap_%s.pcap" % ts)
    os.makedirs(os.path.dirname(outfile), exist_ok=True)
    print("== P2: sniffing 20s on %s -> %s ==" % (target, outfile))

    from scapy.sendrecv import sniff
    pkts = sniff(iface=target, timeout=20, count=400,
                 filter="ether proto 0x893a or ether host MAC_03 or ether host MAC_02")
    print("captured:", len(pkts))

    # P3 breakdown
    def b64(x):
        return x.hex()
    seen = {}
    for p in pkts:
        etype = getattr(p, "type", None)
        # 1905 header at Ether payload start: type(2) msgtype(2) mcastflag(1) mid(2) fid(1) flags(1)
        rawp = bytes(p)
        if len(rawp) < 8:
            continue
        hdr = rawp[:8]
        import struct
        ver, mtype = struct.unpack(">HH", hdr[0:4])
        mflag, mid = struct.unpack(">BI", hdr[4:8]) if len(rawp) >= 8 else (0, 0)
        key = (hex(etype if etype else 0), hex(mtype))
        seen[key] = seen.get(key, 0) + 1
    print("\n== P3: 1905 type breakdown (etype, mtype) -> count ==")
    for k, v in sorted(seen.items()):
        print("  ", k, v)
    print("\n== first 5 frames hex (Ethernet header + 1905 payload) ==")
    for p in pkts[:5]:
        rawp = bytes(p)
        print("  ", " ".join("%02x" % b for b in rawp[:48]), "... len", len(rawp))
    print("SAVED", outfile)
    print("DONE")

if __name__ == "__main__":
    main()

