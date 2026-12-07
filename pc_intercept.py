"""PASSIVE INTERCEPTOR - no spoofing, no forwarding.
Sniff BOTH NICs and log the interesting wire frames:
  - 89-3A          (Nokia wired beacon-detection channel)
  - i1905d multicast  MAC_03  (WCS/1905 mesh)
  - WPS multicast     MAC_01
  - mDNS 5353         (nokiadevice.local)
Tags each frame by side: 193side (28.x NIC) / berylside (8.x NIC).
Purely passive: store=0, sendp never called."""
import os, sys, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sniff, Ether, IP, UDP

LOG = open(os.path.join(os.getcwd(), "pc_intercept.log"), "a", buffering=1)
def log(tag, msg):
    line = "%s %s | %s" % (time.strftime("%H:%M:%S"), tag, msg)
    print(line, flush=True)
    LOG.write(line + "\n")

I1905 = "MAC_03"
WPS   = "MAC_01"
MCAST = (I1905, WPS, "MAC_02")

# map NIC by current IP: 28.x -> 193side, 8.x -> berylside, else skip
targets = []
for key in list(conf.ifaces.keys()):
    o = conf.ifaces[key]
    ip = str(getattr(o, "ip", "") or "")
    low = key.lower()
    if "bluetooth" in low or "loopback" in low or not ip:
        continue
    if ip.startswith("192.168.28"):
        tag = "193side"; targets.append((key, o, ip, tag))
    elif ip.startswith("192.168.8"):
        tag = "berylside"; targets.append((key, o, ip, tag))

for key, o, ip, tag in targets:
    log(tag, "armed on %s (%s)" % (key, ip))

stats = {}   # tag -> [total, {etype:count}]
def make_prd(tag):
    def prd(pkt):
        try:
            if Ether not in pkt:
                return
            raw = bytes(pkt)
            srcmac = pkt[Ether].src.lower()
            dstmac = pkt[Ether].dst.lower()
            etype = pkt[Ether].type
            s = stats.setdefault(tag, [0, {}])
            s[0] += 1
            s[1]["0x%04x" % etype] = s[1].get("0x%04x" % etype, 0) + 1
            # 89-3A
            if etype == 0x893a:
                log(tag, "893a src=%s len=%d tail=%s" % (srcmac, len(raw), raw[24:90].hex()))
                return
            # mDNS
            if pkt.haslayer(UDP) and (pkt[UDP].dport == 5353 or pkt[UDP].sport == 5353):
                payload = bytes(pkt[UDP].payload)
                if b"nokiadevice" in payload:
                    log(tag, "mdns src=%s len=%d (nokiadevice)" % (srcmac, len(payload)))
                    return
            # i1905d / WPS multicast
            if dstmac in MCAST or srcmac in MCAST:
                typ = "WSC" if dstmac == WPS or srcmac == WPS else "i1905d"
                log(tag, "%s src=%s dst=%s len=%d head=%s" % (
                    typ, srcmac, dstmac, len(raw), raw[14:60].hex()))
                return
            # note encrypted CGI to 443 (count only, no content)
            if pkt.haslayer(IP) and pkt.haslayer(UDP):
                pass
        except Exception:
            pass
    return prd

stop = {"flag": False}
secs = int(sys.argv[1]) if len(sys.argv) > 1 else 120

def run_one(key, tag):
    while not stop["flag"]:
        try:
            # bounded window; filter in Python (no BPF string on Windows)
            sniff(iface=key, timeout=30, prn=make_prd(tag), store=0)
        except Exception as e:
            log(tag, "sniff err %s, re-arming" % str(e)[:60])
            time.sleep(3)

def heartbeat():
    while not stop["flag"]:
        time.sleep(20)
        for tag, s in stats.items():
            top = ",".join("%s:%d" % kv for kv in sorted(s[1].items(), key=lambda x:-x[1])[:4])
            log(tag, "HB total=%d top=[%s]" % (s[0], top))

threads = []
for key, o, ip, tag in targets:
    t = threading.Thread(target=run_one, args=(key, tag), daemon=True)
    t.start(); threads.append(t)

hb = threading.Thread(target=heartbeat, daemon=True); hb.start()
log("MAIN", "capturing %d s on %d NICs (%s) - raw counters + 893a/i1905d/WSC/mdns" %
    (secs, len(targets), [t for _,_,_,t in targets]))
time.sleep(secs)
for tag, s in stats.items():
    log(tag, "FINAL total=%d top=%s" % (s[0], sorted(s[1].items(), key=lambda x:-x[1])[:5]))
stop["flag"] = True
log("MAIN", "capture window done, stopping")
for t in threads:
    t.join(timeout=30)
log("MAIN", "DONE (passive interceptor, no spoof/no forward)")

