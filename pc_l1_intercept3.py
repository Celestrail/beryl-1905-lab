"""PC-side Nokia L1 interceptor v3 (topology: PC .212 + phone both on Beryl br-lan):
 - listeners 80/443/8099 logging payload heads
 - mDNS: log all; on ANY 'nokiadevice.local' query -> unicast reply A record -> 192.168.8.212
   (makes the app's live-discovery half resolve the PC as a Nokia device)
 - 89-3A hex tail
 - TCP: 5-tuple dedupe, log first sighting + every 10s
8-min window. Log: pc_l1_capture.log
"""
import os, sys, socket, threading, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ["PATH"] = os.environ.get("PATH", "") + ";C:\\Program Files\\Npcap\\W64"
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sniff, Ether, IP, UDP, Raw, sendp

LOG = open(os.path.join(os.getcwd(), "pc_l1_capture.log"), "w", buffering=1)
def log(m):
    print(m); LOG.write(m + "\n")

def tcp_server(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("0.0.0.0", port)); s.listen(5)
        log("LISTENING tcp %d" % port)
    except Exception as e:
        log("bind %d failed: %s" % (port, str(e)[:80])); return
    while True:
        try:
            c, addr = s.accept()
        except Exception:
            return
        t0 = time.time(); buf = b""
        c.settimeout(3.0)
        def rl(conn, a, p2):
            try:
                while time.time() - t0 < 120:
                    try:
                        d = conn.recv(4096)
                    except socket.timeout:
                        continue
                    if not d: break
                    buf += d
                    log("  TCP%d rx from %s (%d total): %s" % (p2, a[0], len(buf), d[:160]))
                    if len(buf) > 300000: break
                    try:
                        conn.sendall(b'{"result":0,"reason":0}')
                    except Exception:
                        break
            except Exception as e:
                log("  TCP%d end from %s: %s" % (p2, a[0], str(e)[:60]))
            finally:
                log("  TCP%d closed from %s, %d bytes seen" % (p2, a[0], len(buf)))
        threading.Thread(target=rl, args=(c, addr, port), daemon=True).start()

for p in (80, 443, 8099):
    threading.Thread(target=tcp_server, args=(p,), daemon=True).start()

# mDNS unicast A-reply for nokiadevice.local -> 192.168.8.212
def mdns_reply(q_mac, q_ip):
    name = bytes.fromhex("0b6e6f6b6961646576696365056c6f63616c00")          # nokiadevice.local
    ans  = name + bytes.fromhex("000180010000001e0004") + bytes.fromhex("c0a808d4")
    hdr  = bytes.fromhex("0000858000000000000000010000")  # flags QR|AA, an=1
    pkt  = Ether(dst=q_mac, src="MAC_22") / IP(src="192.168.8.212", dst=q_ip, proto=17) / UDP(sport=5353, dport=5353) / Raw(load=hdr + ans)
    sendp(pkt, iface=IFACE, verbose=0)
    log("mDNS-REPLY nokiadevice.local A 192.168.8.212 -> %s (%s)" % (q_ip, q_mac))

names = list(conf.ifaces.keys())
IFACE = None
for n in names:
    if str(getattr(conf.ifaces[n], "ip", "")).startswith("192.168.8"):
        IFACE = n; break
if not IFACE:
    log("no 8.x iface - aborting"); sys.exit(1)
log("sniff iface: " + str(getattr(conf.ifaces[IFACE], "name", IFACE)))

last = {}
lastreply = {}
def prd(pkt):
    ts = time.strftime("%H:%M:%S")
    try:
        if pkt.haslayer("UDP") and pkt["UDP"].dport == 5353:
            payload = bytes(pkt["UDP"].payload)
            src = pkt["IP"].src if "IP" in pkt else "?"
            srcmac = pkt["Ether"].src.lower() if "Ether" in pkt else ""
            flags = int.from_bytes(payload[2:4], "big") if len(payload) >= 4 else -1
            log("%s mDNS %s q=%s" % (ts, src, payload[:14].hex()))
            # reply only to a genuine QUERY (response bit 0x8000 clear) from a
            # NON-self host; never re-reply to our own 0x8580 responses (kills the loop)
            is_query = (flags & 0x8000) == 0
            self_host = (src == "192.168.8.212" or srcmac == "MAC_22")
            if is_query and not self_host and b"nokiadevice" in payload:
                now = time.time()
                if now - lastreply.get(src, 0) > 5:
                    lastreply[src] = now
                    mdns_reply(pkt["Ether"].src, src)
        if pkt.haslayer("TCP"):
            ip = pkt["IP"]
            if ip.src == "192.168.8.153" or ip.dst in ("192.168.8.212", "192.168.8.227"):
                key = (ip.src, int(pkt["TCP"].sport), ip.dst, int(pkt["TCP"].dport))
                now = time.time()
                if key not in last or now - last[key] > 10:
                    last[key] = now
                    log("%s TCP %s:%d -> %s:%d" % (ts, ip.src, key[1], ip.dst, key[3]))
        raw = bytes(pkt)
        if len(raw) > 14 and raw[12:14] == b"\x89\x3a":
            log("%s 893a src=%s len=%d tail=%s" % (ts, raw[6:12].hex(), len(raw), raw[24:90].hex()))
    except Exception:
        pass

log("v3 sniff start (8 min)")
sniff(iface=IFACE, timeout=480, prn=prd, store=0)
log("v3 sniff end")
log("DONE")

