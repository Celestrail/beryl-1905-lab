"""Round 3 - the real 'nokia announce root' with the actual BSGS RGW code.
Findings driving this:
  * 193 only listens on 1905 multicast MAC_03 (unicast got no reaction)
  * 193's BSGS OUI = 0b:01:97 ; its root identity = is_rgwSerialNo = ALCLB2B28282 (itself)
  * 193 already references Beryl MAC 94:83:c4 in 0b:01:97 vendor blocks
Plan: announce the PC as the node hosting RGW-serial ALCLB2B28282 (BSGS root) on the multicast
control group. If 193 recognizes that serial as its provisioned RGW, it opens into client.
Capture 193's reaction on the SAME multicast. Bounded: one round + Beryl-side read.
"""
import os, sys, struct, time, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
os.environ["PATH"] = r"C:\Program Files\Npcap\W64;" + os.environ.get("PATH","")

from scapy.all import conf, Ether, Raw, sendp, sniff
from scapy.utils import wrpcap

names = list(conf.ifaces)
guid = next((n for n in names if conf.ifaces[n].name == "Ethernet 4"), None)
iobj = conf.ifaces[guid]; tf, pcm = iobj.name, iobj.mac
if pcm is None:
    import subprocess
    pcm = subprocess.run(["powershell","-Command","(Get-NetAdapter 'Ethernet 4').MacAddress"],
                         capture_output=True, text=True).stdout.strip().upper().replace(" ",":")
N193="MAC_17"; NBERYL="MAC_09"; MCAST="MAC_03"
BSGS_OUI = bytes.fromhex("0b0197")
RGW_SERIAL = "ALCLB2B28282"   # 193's own is_rgwSerialNo (its BSGS root identity)
print("iface", tf, "| PC", pcm, "| BSGS OUI", BSGS_OUI.hex(), "| RGW serial", RGW_SERIAL)

def h2b(m): return bytes.fromhex(m.replace(":",""))

def bsgs_root_claim(mid, fid, flags=0x80, dst=MCAST):
    """1905 VENDOR (mtype=4) BSGS claim: OUI 0b:01:97, RGW serial as ASCII, PC as the host node."""
    body  = struct.pack(">B H H B B", 0, 0x0004, mid & 0xFFFF, fid, flags)
    serial = RGW_SERIAL.encode("ascii")                 # 12 bytes
    body  += BSGS_OUI                                    # vendor OUI
    body  += struct.pack(">H", len(serial)+6)            # payload len
    body  += h2b(pcm)                                    # host-node MAC = PC
    body  += serial                                      # RGW serial = 193's provisioned root
    return Ether(src=pcm, dst=dst) / Raw(body)

print("\n=== multicast BSGS root-claim (RGW serial ALCLB2B28282, host=PC) x12 ===")
for i in range(12):
    sendp(bsgs_root_claim(0xF400+i, i%8, dst=MCAST), iface=tf, verbose=False)
    time.sleep(0.2)

print("\n=== CAPTURE 30s on multicast control group ===")
ts = datetime.datetime.now().strftime("%H%M%S")
out = os.path.join(os.getcwd(), "out", "pc193_rx3_%s.pcap" % ts)
pkts = sniff(iface=tf, timeout=30, count=1000)
wrpcap(out, pkts)
print("captured", len(pkts), "->", out)

MT={0:"TOPO_DISC",1:"TOPO_NOTIF",2:"TOPO_QUERY",3:"TOPO_RESP",4:"VENDOR",5:"LINKM_Q",6:"LINKM_R",7:"APCFG_SRCH",8:"APCFG_RESP"}
# Count BSGS(0b:01:97) vendor frames BY source, and check if 193's root pointer changed or it answers PC
from collections import Counter
oui_src = Counter(); bsgs_frames=[]
for p in pkts:
    r=bytes(p)
    if len(r)<16 or r[12:14].hex()!="893a": continue
    src=p[Ether].src.lower()
    if BSGS_OUI in r[14:]:
        oui_src[src]+=1
        if src==N193:
            bsgs_frames.append((p,r))
    # 193 addressing the PC specifically?
    if src==N193 and p[Ether].dst.lower()==pcm.lower():
        body=r[14:]; mt=struct.unpack(">H",body[1:3])[0]
        print("  >> 193 UNICAST->PC  %s mid=0x%04x" % (MT.get(mt,"0x%x"%mt), struct.unpack(">H",body[3:5])[0]))
        print("       "," ".join("%02x"%b for b in body[:48]))
print("BSGS(0b:01:97) vendor frames by source:", dict(oui_src))
# does 193's BSGS frame now list the PC MAC as a node (reaction)?
pcmac_bytes = h2b(pcm)
for p,r in bsgs_frames[:6]:
    print("  193-BSGS frame: host-mac=%s, contains-PC-MAC=%s, serial-present=%s" %
          ("?","yes" if pcmac_bytes in r else "no", "yes" if RGW_SERIAL.encode() in r else "no"))
    print("     "," ".join("%02x"%b for b in r[14:14+56]))
print("DONE")

