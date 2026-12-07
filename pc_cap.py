"""Confirm raw open on 'Ethernet 4' + capture 1905/BSGS frames off the 193 cable.
Env fixes + send test + 30s sniff + annotated dump + save pcap.
"""
import os, sys, struct, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ.setdefault("ProgramFiles(x86)", r"C:\Program Files (x86)")
for p in [r"C:\Program Files\Npcap\W64", r"C:\Program Files\Npcap\Npcap\W64", r"C:\Npcap\Npcap\W64"]:
    os.environ["PATH"] = p + ";" + os.environ.get("PATH", "")
os.environ.setdefault("WPCAP_DLL_PATH", r"C:\Program Files\Npcap\W64\npcap.dll")

import scapy
from scapy.all import conf, Ether, Raw, sendp, sniff, wrpcap
print("scapy", scapy.__version__)

names = list(conf.ifaces)
print("ifaces:", [n for n in names])
tf = "Ethernet 4"
guid = None
for n in names:
    i = conf.ifaces[n]
    if "I219" in (i.description or "") or i.name == "Ethernet 4":
        tf = i.name; guid = n; break
print("target friendly:", tf, "| guid:", guid)

i_obj = conf.ifaces[guid]
try:
    pcm = i_obj.mac
except Exception:
    pcm = i_obj.ifaddr[0].address if i_obj.ifaddr else None
    if pcm:
        pcm = pcm.upper().replace(".", ":")
if not pcm:
    import subprocess
    out = subprocess.run(["powershell","-Command",
        "(Get-NetAdapter -IfAlias 'Ethernet 4').MacAddress"],
        capture_output=True, text=True).stdout.strip().replace(" ",":")
    pcm = out
print("PC MAC on", tf, ":", pcm)

def IF(x):
    return guid if guid else (x if isinstance(x, str) and x.startswith("\\Device") else tf)


# raw send sanity (one 32B broadcast null)
try:
    sendp(Ether(src=pcm, dst="MAC_33") / Raw(b"\x00" * 20), iface=IF(tf), verbose=False)
    print("RAW SEND OK")
except Exception as e:
    print("RAW SEND FAILED:", str(e)[:160])

print("\n=== 30s capture of 1905 / BSGS / vendor on 193 segment ===")
ts = datetime.datetime.now().strftime("%H%M%S")
outfile = os.path.join(os.getcwd(), "out", "pc193_%s.pcap" % ts)
os.makedirs(os.path.dirname(outfile), exist_ok=True)
pkts = sniff(iface=IF(tf), timeout=30, count=3000)
print("captured", len(pkts), "frames ->", outfile)
if pkts:
    wrpcap(outfile, pkts)

def p1905(p):
    rawp = bytes(p)
    if len(rawp) < 16:
        return None
    et = rawp[12:14].hex()
    if et != "893a":
        return None
    body = rawp[14:]
    if len(body) < 8:
        return None
    mt = struct.unpack(">H", body[1:3])[0]
    fid = body[5]
    payload = body[6:]
    return dict(src=p[Ether].src, dst=p[Ether].dst, mt=mt,
                mtname={0:"TOPO_DISCOVERY",1:"TOPO_NOTIF",2:"TOPO_QUERY",3:"TOPO_RESP",
                        4:"VENDOR",5:"LINKM_Q",6:"LINKM_R",7:"APCFG_SEARCH",8:"APCFG_RESP",
                        16383:"UNASSOC_LINKM_Q"}.get(mt,"0x%x"%mt),
                fid=fid, payload=payload, full=rawp)

seen = {}
interesting = []
for p in pkts:
    i = p1905(p)
    if not i:
        continue
    key = (i["src"], i["mtname"], i["mt"])
    seen[key] = seen.get(key, 0) + 1
    if i["mt"] == 4 or i["src"].lower().startswith("ac:8f") or b"BSGS" in i["payload"] or b"ALCL" in i["payload"]:
        interesting.append(i)

print("\n=== 1905 traffic (src, type) -> count ===")
for k, v in sorted(seen.items()):
    print("   ", k, v)

print("\n=== frames of interest ===")
for i in interesting[:12]:
    print("   src=%s dst=%s %s fid=%d" % (i["src"], i["dst"], i["mtname"], i["fid"]))
    print("      ", " ".join("%02x" % b for b in i["full"][14:14+min(72, len(i['full'])-14)]))
    for m in [b"BSGS", b"ALCL", b"bsgs", b"alcl"]:
        if m in i["payload"]:
            print("        ^^ contains", m.decode())
if not interesting:
    print("   (none in 30s - 193 silent on 1905; BSGS root-announce not observable here)")
print("DONE")

