import os, sys, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ["PATH"] = os.environ.get("PATH", "") + ";C:\\Program Files\\Npcap\\W64"
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sniff, Ether, IP, UDP, Raw, sendp

LOG = open(os.path.join(os.getcwd(), "pc_l1_capture.log"), "a", buffering=1)
def log(m):
    print(m); LOG.write(m + "\n")

# Dynamic mapping: interface -> its current IPv4 (refreshed every sniff window).
# Answers 'nokiadevice.local' A-record with the receiving interface's own IP,
# so it works on whatever segment the phone is currently on (hotspot, Jim 8.x,
# 193 root 18.x). 89-3A wire tails logged too.
name = bytes.fromhex("0b6e6b6961646576696365056c6f63616c00")  # nokiadevice.local

# Per-segment answer policy: the app's discovery must find the ROOT gateway.
# On the 193 root LAN (18.x) the root IS real 193 at 18.1 - answer with 18.1,
# NOT the PC's own 18.3 (the PC is the extender/agent, not the root). On other
# segments (hotspot/Jim) answer with the NIC's own IP (PC-as-gateway era).
ANSWER_OVERRIDE = {}   # answer with the NIC's own IP (18.3 on the root LAN): the extender-discovery scan must resolve the PC-spoofed beacon, not the root 193

def _iface_ip(n):
    try:
        return str(getattr(conf.ifaces[n], "ip", "") or "")
    except Exception:
        return ""

def _seg_mac(ip):
    """Plain interceptor mode: no per-side identity spoofing. All mDNS/89-3A
    frames carry the PC beacon's own wire MAC so the receiver sees a consistent
    PC0001 device (serial+MAC+IP all agree)."""
    return "MAC_22"       # PC beacon

def _seg_ip(ip):
    """Plain interceptor mode: advertise the NIC's OWN IP (the PC is the device).
    No cross-segment IP faking."""
    return ip

def mdns_answer(iface, reply_ip, q_mac, q_ip):
    adv_ip = _seg_ip(reply_ip)   # claimed IP, not the NIC's own
    ans = name + b"\x00\x01\x80\x01" + (0x0000001e).to_bytes(4, "big") + b"\x00\x04"
    try:
        ans = ans[:-4] + socket_ip(adv_ip)
    except Exception:
        return
    hdr = b"\x00\x00\x85\x80" + b"\x00" * 10 + b"\x00\x01"
    srcmac = _seg_mac(reply_ip)
    pkt = Ether(dst=q_mac, src=srcmac) / IP(src=adv_ip, dst=q_ip, proto=17) / UDP(sport=5353, dport=5353) / Raw(load=hdr + ans)
    try:
        sendp(pkt, iface=iface, verbose=0)
        log("mDNS-REPLY nokiadevice.local A %s -> %s (on %s)" % (adv_ip, q_ip, iface))
    except Exception as e:
        log("mDNS-REPLY FAIL %s" % str(e)[:60])

import socket
def socket_ip(dotted):
    return socket.inet_aton(dotted)

# --- ACTIVE ADVERTISEMENT: root 193 detects a new beacon by mDNS service
# announcements on the LAN, then lists it in its zerotouch Beaconlist. The
# "Looking for your device" page polls that list. So the PC must proactively
# ADVERTISE nokiadevice.local (A-record -> this NIC's own IP + serial TXT) via
# multicast 224.0.0.251:5353 from the LAN NIC - not just answer queries (which
# BSGS's IGMP snooping drops from the WiFi client side).
import socket as _sk
_MCAST = "224.0.0.251"
def _serial_for_ip(ip):
    """Plain interceptor mode: the PC masquerades as its OWN PC0001 beacon on
    every segment - no per-side 195/193 faking."""
    return b"ALCLB2PC0001"

def _build_advert(adv_ip, serial):
    hdr = b"\x00\x00\x81\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00"
    a = name + b"\x00\x01" + b"\x80\x01" + (0x0000001e).to_bytes(4, "big") + b"\x00\x04" + _sk.inet_aton(adv_ip)
    txt = name + b"\x00\x0a" + b"\x80\x01" + (0x0000001e).to_bytes(4, "big") + bytes([len(serial)]) + serial
    return hdr + a + txt
def advertise_loop(iface, tag):
    last_serial = None
    while True:
        try:
            selfip = _iface_ip(iface)
            if selfip and not selfip.startswith("127."):
                serial = _serial_for_ip(selfip)
                adv_ip = _seg_ip(selfip)
                if last_serial is None or serial != last_serial:
                    log("mDNS-ADVERT switch on %s: serial=%s ip=%s mac=%s" %
                        (tag, serial.decode(), adv_ip, _seg_mac(selfip)))
                    last_serial = serial
                payload = _build_advert(adv_ip, serial)
                spm = _seg_mac(selfip)
                pkt = Ether(dst=_MCAST, src=spm) / IP(src=adv_ip, dst=_MCAST, proto=17) / UDP(sport=5353, dport=5353) / Raw(load=payload)
                try:
                    sendp(pkt, iface=iface, verbose=0, loop=0, count=1)
                except Exception as e:
                    log("mDNS-ADVERT FAIL %s" % str(e)[:50])
        except Exception:
            pass
        time.sleep(5)

lastreply = {}
def make_prd(iface, tag):
    def prd(pkt):
        ts = time.strftime("%H:%M:%S")
        try:
            if pkt.haslayer("UDP") and pkt["UDP"].dport == 5353:
                payload = bytes(pkt["UDP"].payload)
                src = pkt["IP"].src if "IP" in pkt else "?"
                flags = int.from_bytes(payload[2:4], "big") if len(payload) >= 4 else -1
                selfip = _iface_ip(iface)
                if b"nokiadevice" in payload and (flags & 0x8000) == 0 and src not in ("?", selfip):
                    now = time.time()
                    if now - lastreply.get((tag, src), 0) > 5:
                        lastreply[(tag, src)] = now
                        mdns_answer(iface, selfip, pkt["Ether"].src, src)
            raw = bytes(pkt)
            if len(raw) > 14 and raw[12:14] == b"\x89\x3a":
                log("%s %s 893a src=%s len=%d tail=%s" % (ts, tag, raw[6:12].hex(), len(raw), raw[24:90].hex()))
        except Exception:
            pass
    return prd

def run(iface, tag):
    if not iface:
        log("%s: skip (no such interface)" % tag); return
    log("%s mdns+wire start on %s" % (tag, iface))
    while True:
        try:
            sniff(iface=iface, timeout=300, prn=make_prd(iface, tag), store=0)
        except Exception as e:
            log("%s sniff err %s, re-arming in 5s" % (tag, str(e)[:60]))
            time.sleep(5)
        log("%s sniff window ended, re-arming" % tag)

# All physical Ethernet interfaces + the PC's wifi that may sit on the phone's
# segment. S9's segment (18.x) = whichever NIC is currently bridged to 193.
ts = []
adv = []
for n in list(conf.ifaces.keys()):
    low = n.lower()
    if "bluetooth" in low or "loopback" in low:
        continue
    ip = _iface_ip(n)
    if not ip or ip.startswith("127."):
        continue
    # only interfaces with a real 192.168.x lease (Jim 8.x / 18.x / 42.x / hotspot 137.x)
    tag = low.replace(" ", "_")
    t = threading.Thread(target=run, args=(n, tag)); t.start(); ts.append(t)
    # proactively announce the PC-spoofed beacon on every LAN NIC so root 193 detects it
    a = threading.Thread(target=advertise_loop, args=(n, tag)); a.daemon = True; a.start(); adv.append(a)
    log("armed+advertise %s (%s)" % (n, ip))
log("mdns+wire v2 armed on %d interfaces (%d ad loops)" % (len(ts), len(adv)))
for t in ts:
    t.join()
log("DONE")

