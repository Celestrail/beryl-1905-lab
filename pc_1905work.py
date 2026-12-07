"""PC-side 1905 capture + Nokia-root spoof on Ethernet 4 (cable into 193).
Requires Npcap. Modes: cap (sniff+dump), spoof <capfile> [replay|claim], watch (capture+send loop).
Fix: scapy needs ProgramFiles env on this box.
"""
import os, sys, struct, datetime

# --- scapy env fix (this box's shell env lacks ProgramFiles) ---
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
os.environ.setdefault("PATH", r"C:\Npcap\Npcap\W64;C:\Program Files\Npcap\W64;" + os.environ.get("PATH", ""))

from scapy.all import conf, Ether, Raw, sniff, sendp
import scapy
print("scapy", scapy.__version__, "| npcap module:", os.path.exists(r"C:\Npcap\Npcap\W64\npcap.dll") or os.path.exists(r"C:\Program Files\Npcap\W64\npcap.dll"))

ET_1905 = 0x893A
MCAST13 = "MAC_03"

def iface():
    for i in conf.ifaces:
        if "I219" in i.name or "Ethernet 4" in i.name:
            return i.name
    ups = [i.name for i in conf.ifaces if "i219" in i.name.lower() or ("ethernet" in i.name.lower() and "4" in i.name)]
    return ups[0] if ups else None

def parse1905(p):
    rawp = bytes(p)
    et = rawp[12:14].hex() if len(rawp) > 14 else "?"
    if et != "%04x" % ET_1905 and et != "893a":
        return None
    body = rawp[14:]
    if len(body) < 8:
        return None
    version = body[0]
    mtype = struct.unpack(">H", body[1:3])[0]
    flags_mid = body[3:5].hex()
    mid = struct.unpack(">H", body[5:7])[0]
    fid = body[7]
    payload = body[8:]
    return dict(version=version, mtype=mtype, mtype_name={
        0: "TOPOLOGY_DISCOVERY", 1: "TOPOLOGY_NOTIFICATION", 2: "TOPOLOGY_QUERY",
        3: "TOPOLOGY_RESPONSE", 5: "LINK_METRIC_QUERY", 6: "LINK_METRIC_RESPONSE",
        7: "AP_AUTOCONFIGURATION_SEARCH", 8: "AP_AUTOCONFIGURATION_RESPONSE",
        4: "VENDOR_SPECIFIC", 16383: "UNASSOC_STA_LINK_METRIC_QUERY"}.get(mtype, "0x%x" % mtype),
        mid=mid, fid=fid, payload=payload, full=rawp,
        src=p[Ether].src, dst=p[Ether].dst, len=len(rawp))

def cmd_cap():
    tf = iface()
    print("sniffing 25s on", tf)
    ts = datetime.datetime.now().strftime("%H%M%S")
    outfile = os.path.join(os.getcwd(), "out", "pc193_1905_%s.pcap" % ts)
    os.makedirs(os.path.dirname(outfile), exist_ok=True)
    pkts = sniff(iface=tf, timeout=25, count=600,
                 filter="ether proto 0x893a or ether host MAC_03 or ether host MAC_02",
                 offline=False)
    print("captured", len(pkts), "frames ->", outfile)
    from scapy.utils import wrpcap
    wrpcap(outfile, [p for p in pkts])
    seen = {}
    interesting = []
    for p in pkts:
        info = parse1905(p)
        if not info:
            continue
        key = (info["src"], info["mtype_name"], info["len"])
        seen[key] = seen.get(key, 0) + 1
        if info["mtype"] == 4 or b"BSGS" in info["payload"] or info["src"].lower().startswith("ac:8f"):
            interesting.append(info)
    print("=== 1905 traffic on PC's segment (src, type, len) -> count ===")
    for k, v in sorted(seen.items()):
        print("  ", k, v)
    print("=== frames of interest (vendor/193/BSGS) hex ===")
    for i in interesting[:8]:
        print("  src=%s dst=%s %s len=%d" % (i["src"], i["dst"], i["mtype_name"], i["len"]))
        print("   ", " ".join("%02x" % b for b in i["full"][14:14+min(64, len(i["full"])-14)]))
        open(os.path.join(os.getcwd(), "out", "pc193_interesting.txt"), "a", "wb").write(i["full"] + b"\n")
    print("DONE-CAP")

def cmd_spoof():
    # Phase 2: forge 'PC is a Nokia RGW root'. Two candidates:
    #  A) replay a captured 193 root-announce with src/identity swapped to PC's MAC
    #  B) generic claim: VENDOR_SPECIFIC w/ OUI field + topology claim
    # For now: broadcast a TOPOLOGY_DISCOVERY-ish hello + VENDOR frame as PC MAC,
    # and OBSERVE 193's reaction on the same segment (its 1905 traffic).
    tf = iface()
    pcmac = conf.getmac(tf)
    print("iface", tf, "PC MAC", pcmac)
    print("sending 6x 1s apart: VENDOR_SPECIFIC (OUI ac:8f:a9 placeholder + 'BSGS') + AP_AUTOCONFIGURATION_SEARCH")
    import time
    vbody = struct.pack(">BH", 1, 4) + struct.pack(">BIH", 0, 0x893A, 0) + b"BSGS"
    # NOTE: mtype field = 4 => VENDOR_SPECIFIC; we put a minimal body. The 'code' will be learned
    # from the capture in cmd_cap (PC's 193-segment capture should show 193's own announce if any).
    for i in range(6):
        f1 = Ether(src=pcmac, dst=MCAST13) / Raw(b"\x00\x01" + struct.pack(">H", 4) + struct.pack(">I", 0) + b"\x00" + vbody[4:])
        f2 = Ether(src=pcmac, dst=MCAST13) / Raw(b"\x00\x01" + struct.pack(">H", 7) + struct.pack(">H", 0x7777) + b"\x00")
        sendp(f1, iface=tf, verbose=False)
        sendp(f2, iface=tf, verbose=False)
        print("round %d sent" % i)
        time.sleep(1)
    print("now capture 15s to read 193's reaction (run: cap again)")
    pkts = sniff(iface=tf, timeout=15, count=300,
                 filter="ether proto 0x893a and (ether src MAC_17 or ether host %s)" % pcmac)
    print("193 reaction frames:", len(pkts))
    for p in pkts[:10]:
        info = parse1905(p)
        if info:
            print("  ", info["src"], info["mtype_name"], "mid=0x%x" % info["mid"],
                  "payload:", " ".join("%02x" % b for b in info["payload"][:48]))
    print("DONE-SPOOF")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: cap | spoof"); sys.exit(1)
    if sys.argv[1] == "cap":
        cmd_cap()
    elif sys.argv[1] == "spoof":
        cmd_spoof()

