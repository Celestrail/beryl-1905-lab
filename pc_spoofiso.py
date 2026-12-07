"""ISOLATED BSGS SPOOF: 193 unplugged from main net (PC cable only).
Stage 0: verify on Beryl that 193 left the main net (no neighbor, no wifi client).
Stage 1: spoof stream - PC as BSGS root (foreign serial ALCLPC000001, OUI 0b:01:97,
         Beryl's real hash blob) + topology claiming 195 as child + APCFG search.
Stage 2: capture 193's reaction (does it carry PC-MAC/fake-serial? address PC?).
Stage 3: 193 UI at 18.1 - live is_rgwSerialNo / root_info / workMode read.
"""
import os, sys, struct, time, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
os.environ["PATH"] = r"C:\Program Files\Npcap\W64;" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, Ether, Raw, sendp, sniff

names = list(conf.ifaces)
guid = next((n for n in names if conf.ifaces[n].name == "Ethernet 4"), None)
iobj = conf.ifaces[guid]; tf = iobj.name
pcm = getattr(iobj, "mac", None) or "MAC_29"
def h2b(m): return bytes.fromhex(m.replace(":", ""))

MCAST = "MAC_03"
M193 = "MAC_17"; M195 = "MAC_24"; MBERYL = "MAC_09"
S195 = "ALCLB2A55934"; SFAKE = "ALCLPC000001"     # 12 chars, ALCL-prefixed, foreign to 193
BSGS = bytes.fromhex("0b0197")
HASH20 = bytes.fromhex("49da1374f9f7d13fd3f20a262010478664e9fbfa")  # Beryl's real blob
CAP  = bytes.fromhex("0d0001000e00010080000201018100020100b300010200000000000000")

print("iface", tf, "| PC-MAC", pcm, "| fake-root-serial", SFAKE)

# ---------- Stage 0: isolation verified on Beryl ----------
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("ip neigh | grep -i 'ac:8f:a9'", timeout=15)
print("\n== Stage0: 193 on Beryl ==", out.strip() or "(GONE - unplugged OK)")
rc, out2, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -i -B1 -A2 'ac:8f:a9'", timeout=25)
print("conn_map 193:", out2.strip() or "(GONE)")
rc, out3, err = b.run("ubus call wifi status 2>/dev/null | grep -i 'ac:8f:a9' | head -3", timeout=25)
print("193 as wifi client on Beryl:", out3.strip() or "(none - not re-associated over wifi)")
b.close()

# Definitive isolation check: any LIVE 193 frames on Beryl's eth1 in the last 12s?
# STALE neighbor entries = aging cache (likely detached). REACHABLE + live frames = still cabled.
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, outn, err = b.run("ip neigh | grep -i 'ac:8f:a9' || true", timeout=15)
neigh = outn.strip()
print("neighbor state:", neigh or "(entry GONE - clean detach)")
rc, outc, err = b.run("timeout 12 tcpdump -i eth1 -c 200 -e 'ether host MAC_17' 2>/dev/null | grep -c 'MAC_17' || echo 0", timeout=30)
live_frames = outc.strip().splitlines()[-1].strip()
print("live 193 frames on Beryl eth1 (12s):", live_frames)
rc, outl, err = b.run("tail -3 /var/log/i1905d.log | grep -c 'ac:8f:a9' || echo 0", timeout=20)
print("recent i1905d 193 lines:", outl.strip())
b.close()
still_attached = ("REACHABLE" in neigh.upper()) or (live_frames not in ("0", "", "none"))
if still_attached:
    print("\nABORT: 193 is STILL attached to the main net (REACHABLE or live frames present).")
    print("Unplug 193's cable from 195 now, wait 60s for entries to age out, and re-run. Not spoofing while competing.")
    print("DONE"); sys.exit(0)
print("\nISOLATION CONFIRMED: 193 off main net (only stale cache / no live frames). Proceeding.")

# ---------- Stage 1: spoof stream on the PC segment ----------
def m1(mtype, mid, fid, flags=0x80):
    return struct.pack(">BH H B B", 0, mtype, mid & 0xFFFF, fid, flags)

def f_vendor_root(hashblob):
    """BSGS VENDOR (mtype4): OUI 0b0197 + root-MAC (PC) + len 0x12 + 18B payload (hash+2)."""
    body = m1(0x0004, 0xF000, 0)
    body += BSGS + h2b(pcm) + b"\x00\x00\x00\x12" + hashblob[:18] + b"\x00\x00"
    return body

def f_topo_root_child195():
    """TOPO_DISC: PC is the root node (OUI c00100), child = 195 (OUI 0d capacity TLV)."""
    body = m1(0x0000, 0xF100, 0)
    body += b"\xc0\x01\x00" + b"\x06" + h2b(pcm) + CAP
    return body

def f_topo_child195_only():
    """TOPO_DISC listing 195 as a node (mirror of 193's 0x0794 shape, node=195)."""
    body = m1(0x0000, 0xF200, 0)
    body += b"\xc0\x01\x00" + b"\x06" + h2b(M195) + b"\x00"*22
    return body

def f_apcfg_search():
    return m1(0x0007, 0xF300, 0, 0xc0)

payloads = [
    ("vendor-root(beryl-hash)", f_vendor_root(HASH20)),
    ("vendor-root(zero-hash)",  f_vendor_root(bytes(18))),
    ("vendor-root(fake-serial)", m1(0x0004, 0xF400, 0) + BSGS + h2b(pcm) + b"\x00\x00\x00\x0c" + SFAKE.encode()),
    ("topo PC-root 195-child",  f_topo_root_child195()),
    ("topo 195-node",           f_topo_child195_only()),
    ("apcfg-search",            f_apcfg_search()),
]
print("\n== Stage1: spoof stream 45s (multicast + unicast to 193) ==")
t_end = time.time() + 45
n = 0
while time.time() < t_end:
    for name, p in payloads:
        raw = p
        sendp(Ether(src=h2b(pcm), dst=MCAST) / Raw(raw), iface=tf, verbose=False); n += 1
        sendp(Ether(src=h2b(pcm), dst=M193) / Raw(raw), iface=tf, verbose=False); n += 1
    time.sleep(0.2)
print("sent frames:", n)

# ---------- Stage 2: reaction capture ----------
ts = datetime.datetime.now().strftime("%H%M%S")
outf = os.path.join(os.getcwd(), "out", "pc193_iso_%s.pcap" % ts)
print("\n== Stage2: 40s reaction capture ==")
pk = sniff(iface=tf, timeout=40, count=2000)
wrpcap(outf, pk) if False else None
from scapy.utils import wrpcap
wrpcap(outf, pk)
print("captured", len(pk), "->", outf)
MT = {0:"TOPO_DISC",1:"TOPO_NOTIF",2:"TOPO_QUERY",3:"TOPO_RESP",4:"VENDOR",5:"LMQ",6:"LMR",7:"APCFG_SRCH",8:"APCFG_RESP"}
c_flip = c_addrpc = c_apply = 0
for p in pk:
    r = bytes(p)
    if len(r) < 16 or r[12:14].hex() != "893a":
        continue
    src = p[Ether].src.lower(); dst = p[Ether].dst.lower()
    body = r[14:]; mt = struct.unpack(">H", body[1:3])[0]
    haspc = h2b(pcm) in r
    hasfake = SFAKE.encode() in r
    if src == M193 and (haspc or hasfake): c_flip += 1
    if src == M193 and dst == pcm.lower(): c_addrpc += 1
    if src == M193 and mt == 8: c_apply += 1
print("193 frames carrying PC-MAC/fake-serial:", c_flip)
print("193 frames addressing PC:", c_addrpc)
print("193 APCFG_RESPONSE:", c_apply)
# show a few 193 vendor frames
shown = 0
for p in pk:
    r = bytes(p)
    if len(r) < 16 or r[12:14].hex() != "893a": continue
    if p[Ether].src.lower() != M193: continue
    body = r[14:]
    if struct.unpack(">H", body[1:3])[0] == 4:
        print("  193 VENDOR:", " ".join("%02x" % x for x in body[:40]))
        shown += 1
        if shown >= 3: break
    if shown >= 3: break

# ---------- Stage 3: 193 UI live read ----------
print("\n== Stage3: 193 UI @18.1 live state ==")
from nokia_beacon2 import Beacon2
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
try:
    nn = Beacon2("192.168.18.1", "admin", PASS)
    if nn.login():
        wm = nn.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        ms = nn.get("mesh_status_web_app.cgi")
        print("workMode:", wm)
        print("root_info:", ms.get("root_info"))
        print("is_rgwSerialNo:", ms.get("is_rgwSerialNo"))
        print("beacons:", ms.get("beacon_detail"), "entries:", ms.get("beaconEntries"))
    else:
        print("18.1 login FAILED:", nn.login())
except Exception as ex:
    print("18.1 unreachable:", str(ex)[:80])
print("\nDONE")


