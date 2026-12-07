"""L3 BRIDGE + INTERCEPTOR: PC shuttles IP between 28.x (Ethernet 4 / 193 side)
and 8.x (Wi-Fi 2 / Beryl side). No NAT (unavailable), no L2 inject (Wi-Fi).
Every forwarded packet is logged [FWD]; every 893A/i1905d/WSC/mDNS/ARP frame
on both sides is logged - that is the interception. Loop-safe: our own TX
frames are filtered by src-MAC."""
import os, sys, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sniff, Ether, IP, UDP, ARP, Raw, sendp

LOG = open(os.path.join(os.getcwd(), "pc_bridge.log"), "a", buffering=1)
def log(tag, msg):
    line = "%s %s | %s" % (time.strftime("%H:%M:%S"), tag, msg)
    print(line, flush=True)
    LOG.write(line + "\n")

# --- NIC selection by current IP ---
def find_if(prefix):
    for k in list(conf.ifaces.keys()):
        o = conf.ifaces[k]
        ip = str(getattr(o, "ip", "") or "")
        if ip.startswith(prefix):
            return k, o
    return None, None
ETH4, eth4 = find_if("192.168.28")
WF2,  wf2  = find_if("192.168.8")
if not ETH4 or not WF2:
    print("ABORT: need both 28.x (Ethernet 4) and 8.x (Wi-Fi 2) NICs"); sys.exit(1)
log("BR", "bridge armed: 28-side=%s(%s) 8-side=%s(%s)" % (
    ETH4, conf.ifaces[ETH4].ip, WF2, conf.ifaces[WF2].ip))
MY_28 = conf.ifaces[ETH4].mac      # PC's 28.x MAC (e4:54:...)
MY_8  = conf.ifaces[WF2].mac      # PC's 8.x MAC  (bc:fd:...)

# known MAC table (learned ARP overrides)
MACS = {"192.168.8.1":"MAC_08","192.168.8.195":"MAC_24",
        "192.168.8.212":MY_8,"192.168.28.1":"MAC_17",
        "192.168.28.2":MY_28}

stats = {}
def _st(side, key, n=1):
    s = stats.setdefault(side, {})
    s[key] = s.get(key, 0) + n

def fwd_28_to_8(pkt):
    """packet on 28-side addressed to 8.x -> send on Wi-Fi 2"""
    dst = pkt[IP].dst; src = pkt[IP].src
    dmac = MACS.get(dst, "MAC_08")
    fwd = Ether(src=MY_8, dst=dmac) / pkt[IP]
    try:
        sendp(fwd, iface=WF2, verbose=0)
        _st("28to8", "fwd")
        log("FWD", "28->8  %s -> %s (%s) len=%d" % (src, dst, dmac, len(bytes(pkt[IP]))))
    except Exception as e:
        _st("28to8", "fail"); log("FWD", "28->8 FAIL %s->%s: %s" % (src, dst, str(e)[:50]))

def fwd_8_to_28(pkt):
    dst = pkt[IP].dst; src = pkt[IP].src
    dmac = MACS.get(dst, "MAC_17")
    fwd = Ether(src=MY_28, dst=dmac) / pkt[IP]
    try:
        sendp(fwd, iface=ETH4, verbose=0)
        _st("8to28", "fwd")
        log("FWD", "8->28  %s -> %s (%s) len=%d" % (src, dst, dmac, len(bytes(pkt[IP]))))
    except Exception as e:
        _st("8to28", "fail"); log("FWD", "8->28 FAIL %s->%s: %s" % (src, dst, str(e)[:50]))

def interest(tag, pkt):
    raw = bytes(pkt)
    etype = pkt[Ether].type
    smac = pkt[Ether].src.lower(); dmac = pkt[Ether].dst.lower()
    if etype == 0x893a:
        _st(tag, "893a"); log("893A", "%s src=%s len=%d tail=%s" % (tag, smac, len(raw), raw[24:90].hex())); return True
    if dmac in ("MAC_03","MAC_01"):
        _st(tag, "i1905d"); log("i1905", "%s src=%s dst=%s len=%d head=%s" % (tag, smac, dmac, len(raw), raw[14:58].hex())); return True
    if pkt.haslayer(ARP):
        a = pkt[ARP]
        if a.op in (1,2):
            MACS[a.psrc] = a.hwsrc.lower()
            _st(tag, "arp")
            if a.psrc.startswith(("192.168.28","192.168.8")):
                log("ARP", "%s %s is %s" % (tag, a.psrc, MACS[a.psrc]))
        return True
    if pkt.haslayer(UDP) and (pkt[UDP].dport == 5353 or pkt[UDP].sport == 5353):
        p = bytes(pkt[UDP].payload)
        if b"nokiadevice" in p:
            _st(tag, "mdns"); log("MDNS", "%s src=%s nokiadevice len=%d" % (tag, smac, len(p)))
        return True
    return False

def side28(pkt):
    if interest("193side", pkt): return
    if Ether.src in pkt and pkt[Ether].src.lower() == MY_28.lower():
        return                      # our own TX on 28 side, ignore
    if IP in pkt and pkt[IP].dst.startswith("192.168.8"):
        fwd_28_to_8(pkt)

def side8(pkt):
    if interest("berylside", pkt): return
    if Ether.src in pkt and pkt[Ether].src.lower() == MY_8.lower():
        return
    if IP in pkt and pkt[IP].dst.startswith("192.168.28"):
        fwd_8_to_28(pkt)

def run(iface, fn, tag):
    while True:
        try:
            sniff(iface=iface, timeout=30, prn=fn, store=0, lfilter=lambda p: Ether in p)
        except Exception as e:
            log(tag, "sniff err %s, re-arm" % str(e)[:50]); time.sleep(3)

stop = {"f": False}
def hb():
    while not stop["f"]:
        time.sleep(20)
        log("HB", "28to8=%s 8to28=%s 193side=%s berylside=%s" % (
            stats.get("28to8",{}), stats.get("8to28",{}),
            {k:v for k,v in stats.get("193side",{}).items()},
            {k:v for k,v in stats.get("berylside",{}).items()}))
threading.Thread(target=run, args=(ETH4, side28, "193side"), daemon=True).start()
threading.Thread(target=run, args=(WF2,  side8,  "berylside"), daemon=True).start()
threading.Thread(target=hb, daemon=True).start()
log("BR", "BRIDGE+INTERCEPT running (Ctrl-C / kill pid to stop)")
try:
    while True: time.sleep(10)
except KeyboardInterrupt:
    pass

