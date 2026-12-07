"""Lightweight mDNS responder + wire logger (hotspot + wifi2), running alongside the L1 beacon server.
Answers 'nokiadevice.local' queries: hotspot->192.168.137.1, wifi2->192.168.8.212.
Logs 89-3A tails + TCP 5-tuples to pc_l1_capture.log.
"""
import os, sys, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ["PATH"] = os.environ.get("PATH", "") + ";C:\\Program Files\\Npcap\\W64"
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sniff, Ether, IP, UDP, Raw, sendp

LOG = open(os.path.join(os.getcwd(), "pc_l1_capture.log"), "a", buffering=1)
def log(m):
    print(m); LOG.write(m + "\n")

byip = {}
for n in conf.ifaces.keys():
    ip = str(getattr(conf.ifaces[n], "ip", ""))
    if ip:
        byip[ip] = n
HS = byip.get("192.168.137.1")
WIFI = byip.get("192.168.8.212")
log("mdns+wire: hotspot=%s wifi2=%s" % (HS, WIFI))

def mdns_answer(iface, reply_ip, q_mac, q_ip):
    name = bytes.fromhex("0b6e6b6961646576696365056c6f63616c00")
    ans = name + b"\x00\x01\x80\x01" + (0x0000001e).to_bytes(4, "big") + b"\x00\x04" + bytes.fromhex("c0a88901")
    if reply_ip != "192.168.137.1":
        ans = ans[:-4] + bytes.fromhex("c0a808d4")
    hdr = b"\x00\x00\x85\x80" + b"\x00" * 10 + b"\x00\x01"
    try:
        srcmac = conf.ifaces[iface].mac if iface in conf.ifaces and hasattr(conf.ifaces[iface], "mac") else "MAC_22"
    except Exception:
        srcmac = "MAC_22"
    pkt = Ether(dst=q_mac, src=srcmac) / IP(src=reply_ip, dst=q_ip, proto=17) / UDP(sport=5353, dport=5353) / Raw(load=hdr + ans)
    try:
        sendp(pkt, iface=iface, verbose=0)
        log("mDNS-REPLY nokiadevice.local A %s -> %s" % (reply_ip, q_ip))
    except Exception as e:
        log("mDNS-REPLY FAIL %s" % str(e)[:60])

lastreply = {}
def make_prd(tag, self_ip, iface, reply_ip):
    def prd(pkt):
        ts = time.strftime("%H:%M:%S")
        try:
            if pkt.haslayer("UDP") and pkt["UDP"].dport == 5353:
                payload = bytes(pkt["UDP"].payload)
                src = pkt["IP"].src if "IP" in pkt else "?"
                flags = int.from_bytes(payload[2:4], "big") if len(payload) >= 4 else -1
                if b"nokiadevice" in payload and (flags & 0x8000) == 0 and src not in ("?", self_ip):
                    now = time.time()
                    if now - lastreply.get((tag, src), 0) > 5:
                        lastreply[(tag, src)] = now
                        mdns_answer(iface, reply_ip, pkt["Ether"].src, src)
            raw = bytes(pkt)
            if len(raw) > 14 and raw[12:14] == b"\x89\x3a":
                log("%s %s 893a src=%s len=%d tail=%s" % (ts, tag, raw[6:12].hex(), len(raw), raw[24:90].hex()))
        except Exception:
            pass
    return prd

def run(iface, tag, self_ip, reply_ip):
    if not iface:
        log("%s: skip" % tag); return
    log("%s mdns+wire start" % tag)
    while True:   # loop: sniff's timeout expires; re-sniff forever so the
                  # responder survives indefinitely (was one 480s pass)
        sniff(iface=iface, timeout=300, prn=make_prd(tag, self_ip, iface, reply_ip), store=0)
        log("%s sniff window ended, re-arming" % tag)

ts = []
if HS:
    t = threading.Thread(target=run, args=(HS, "HSOT", "192.168.137.1", "192.168.137.1")); t.start(); ts.append(t)
if WIFI:
    t = threading.Thread(target=run, args=(WIFI, "WIFI2", "192.168.8.212", "192.168.8.212")); t.start(); ts.append(t)
log("mdns+wire armed")
for t in ts:
    t.join()
log("DONE")

