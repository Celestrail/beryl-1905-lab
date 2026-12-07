"""FIRE 195 IDENTITY AS ROOT onto 193's UPLINK (PC now cabled into 193's WAN/uplink port).
Two shapes per cycle: (a) generic-1905 autoconfig/search + topology(195=root,193=child) from 195 MAC,
(b) BSGS-native structure cloned from 193's own capture, re-sourced to 195 MAC + 195 serial ALCLB2A55934.
Reaction tells on the wire: 193 native-claim now references 195 (reparent), 193 emits APCFG_RESPONSE,
or 193 challenges. Beryl-side adoption checked after (still expected 0 until user re-plugs)."""
import os, sys, struct, time, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
os.environ["PATH"] = r"C:\Program Files\Npcap\W64;" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, Ether, Raw, sendp, sniff
from scapy.utils import wrpcap

names = list(conf.ifaces)
guid = next((n for n in names if conf.ifaces[n].name == "Ethernet 4"), None)
iobj = conf.ifaces[guid]; tf = iobj.name
def h2b(m): return bytes.fromhex(m.replace(":", ""))
MCAST = "MAC_03"
M193 = "MAC_17"; M195 = "MAC_24"
S195 = "ALCLB2A55934"; S195b = S195.encode()
BSGS = bytes.fromhex("0b0197")
CAP  = bytes.fromhex("0d0001000e00010080000201018100020100b300010200000000000000")
# 193's native BSGS root-claim prefix (verbatim from capture) + serial TLV framing:
#   0b001a e03005 01 0014 f74dc472 0101 0c <12B serial> 0101 0006 <4B mac>
NPFX = bytes.fromhex("0b001ae03005010014f74dc4720101")   # up to "0c" serial-TLV hdr
NTLV = bytes.fromhex("01010006")                          # trailing 4B-mac TLV hdr
MAC195T = h2b("e0:1f:2b:d1")
print("iface", tf, "| root-claim identity =", S195, "(", M195, ")")

def m1(mtype, mid, fid, flags=0x80):
    return struct.pack(">BH H B B", 0, mtype, mid & 0xFFFF, fid, flags)

# (a) generic 1905 from 195: APCFG search + topology (195 root, 193 child)
def g_apcfg():  return m1(0x0007, 0x6A00, 0, 0xc0) + b"\xc0\x01\x00" + b"\x06" + h2b(M193) + CAP
def g_topo():   return m1(0x0000, 0x6B00, 0) + b"\xc0\x01\x00" + b"\x06" + h2b(M193) + CAP

# (b) BSGS-native, re-sourced to 195 identity
def n_bsgs(mid):
    return m1(0x0004, mid, 0) + NPFX + b"\x0c" + S195b + NTLV + MAC195T

payloads = [g_apcfg(), g_topo(), n_bsgs(0x6C00)]
print("== PRE-CHECK: 10s baseline on this segment ==")
pre = sniff(iface=tf, timeout=10, count=400)
pre193 = [p for p in pre if len(bytes(p))>16 and p[Ether].src.lower()==M193]
pre893a = [p for p in pre193 if bytes(p)[12:14].hex()=="893a"]
prearp  = [p for p in pre193 if bytes(p)[12:14].hex()=="0806"]
preall  = sum(1 for p in pre if bytes(p)[12:14] in (b"\x89\x3a",) )
print("193 frames: total=%d  1905=%d  arp=%d" % (len(pre193), len(pre893a), len(prearp)))
if not pre193:
    print("!! NO 193 frames at all on this segment - cable not reaching 193's uplink, or 193 off.")
    print("Firing anyway is pointless - ABORT, check the cable/port.")
    print("DONE"); sys.exit(0)
for p in pre893a[:4]:
    r = bytes(p); body = r[14:]
    print("  193 1905: type=0x%04x" % struct.unpack('>H',body[1:3])[0],
          "| " + " ".join("%02x"%x for x in body[:36]))

print("== firing 195-as-root on 193 uplink, 60s ==")
t_end = time.time() + 60; n = 0
i = 0
while time.time() < t_end:
    p = payloads[i % 3]; i += 1
    sendp(Ether(src=h2b(M195), dst=MCAST) / Raw(p), iface=tf, verbose=False); n += 1
    sendp(Ether(src=h2b(M195), dst=M193) / Raw(p), iface=tf, verbose=False); n += 1
    time.sleep(0.15)
print("sent:", n)

ts = datetime.datetime.now().strftime("%H%M%S")
outf = os.path.join(os.getcwd(), "out", "pc193_up195_%s.pcap" % ts)
print("\n== 45s reaction capture ==")
pk = sniff(iface=tf, timeout=45, count=2500)
wrpcap(outf, pk)
MT = {0:"TOPO_DISC",1:"TOPO_NOTIF",2:"TOPO_QUERY",3:"TOPO_RESP",4:"VENDOR",5:"LMQ",6:"LMR",7:"APCFG_SRCH",8:"APCFG_RESP"}
c_rep = c_apr = c_challenge = 0
sample193 = []
for p in pk:
    r = bytes(p)
    if len(r) < 16 or r[12:14].hex() != "893a": continue
    src = p[Ether].src.lower(); body = r[14:]
    mt = struct.unpack(">H", body[1:3])[0]
    if src == M193:
        if S195b in r or h2b(M195) in body[14:]:  # 193 now carries 195's identity
            c_rep += 1
        if mt == 8: c_apr += 1
        if mt == 4 and NPFX[:6] not in body:  # a DIFFERENT vendor structure = challenge/submit
            c_challenge += 1
        if len(sample193) < 6 and mt in (0,4,7,8):
            sample193.append((MT.get(mt), body[:44]))
print("193 frames now carrying 195 identity (RE-PARENT):", c_rep)
print("193 APCFG_RESPONSE:", c_apr)
print("193 new-structure vendor (challenge/submit):", c_challenge)
for tag, b in sample193:
    print("   193 %-10s:" % tag, " ".join("%02x"%x for x in b))

# quick wire-level: is 193 still claiming itself root, or did its native claim change?
print("\n== Beryl side (expect no adoption yet - uplink still held by PC) ==")
try:
    from beryl_ssh import BerylSSH
    b = BerylSSH()
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9'", timeout=25)
    print(out.strip() or "(193 not on Beryl main net - correct, PC holds the uplink)")
    b.close()
except Exception as ex:
    print("beryl check err:", str(ex)[:60])
print("\nVERDICT: if c_rep or c_apr > 0 -> 193 reparented to 195 on the uplink = CLIENT MODE. "
      "Now re-plug 193's uplink to the main net and Beryl snatches.")
print("DONE")

