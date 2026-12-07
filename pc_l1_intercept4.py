"""Interceptor v4 - capture what the APK sends (topology: phone .213 + PC .212 + 193 .193 on Beryl br-lan).
 - listeners 80/443/8099 logging PAYLOAD heads (TLS SNI / plaintext JSON)
 - mDNS: log all; answer genuine 'nokiadevice.local' queries (non-self) -> A 192.168.8.212, 5s dedupe
 - 89-3A hex tail (watch 193 MAC_17 root-claim change)
 - TCP: dedupe by 5-tuple, log first + every 8s; watch phone .213 -> .212(PC)/.193 + any 137.x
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

def tls_sni(buf):
    if buf[:1] != b"\x16":
        return ""
    i = 4
    try:
        while i + 4 <= len(buf):
            ln = int.from_bytes(buf[i+1:i+3], "big")
            if i + 1 + ln > len(buf): break
            chunk = buf[i:i+3+ln]; i += 3 + ln
            if buf[i-3] == 0x16:  # handshake
                j = i + 4
                if buf[j:j+1] == b"\x01":  # ClientHello
                    plen = int.from_bytes(buf[j+3:j+5], "big")
                    body = buf[j+5:j+5+plen] if j+5+plen <= len(buf) else buf[j+5:]
                    if body[:1] == b"\x03":
                        pos = 2 + body[2]
                        alen = int.from_bytes(body[pos:pos+2], "big") if pos+2 <= len(body) else 0
                        pos += 2
                        if alen:
                            ext = body[pos:pos+alen]
                            p = 0
                            while p + 4 <= len(ext):
                                et = int.from_bytes(ext[p:p+2], "big")
                                el = int.from_bytes(ext[p+2:p+4], "big")
                                if et == 0:
                                    return ext[p+4:p+4+el-2].decode(errors="replace")
                                p += 4 + el
    except Exception:
        pass
    return ""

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
        t0 = time.time(); buf = b""; lastlog = 0.0
        c.settimeout(3.0)
        def rl(conn, a, p2):
            try:
                while time.time() - t0 < 180:
                    try:
                        d = conn.recv(4096)
                    except socket.timeout:
                        continue
                    if not d: break
                    buf += d
                    now = time.time()
                    tag = " [TLS SNI=%s]" % tls_sni(d) if tls_sni(d) else ""
                    if now - lastlog > 4 or len(d) < 300:
                        lastlog = now
                        log("  TCP%d rx from %s%s (%d total): %s" % (p2, a[0], tag, len(buf), (d[:160] + tag).replace("\n","")))
                    if len(buf) > 400000: break
                    try:
                        conn.sendall(b'{"result":0,"reason":0}')
                    except Exception:
                        break
            except Exception as e:
                log("  TCP%d end from %s: %s | payloadhead: %s" % (p2, a[0], str(e)[:50], buf[:120]))
            finally:
                log("  TCP%d closed from %s, %d bytes; head: %s" % (p2, a[0], len(buf), buf[:200]))
        threading.Thread(target=rl, args=(c, addr, port), daemon=True).start()

for p in (80, 443, 8099):
    threading.Thread(target=tcp_server, args=(p,), daemon=True).start()

def mdns_reply(q_mac, q_ip):
    name = bytes.fromhex("0b6e6b6961646576696365056c6f63616c00")  # nokiadevice.local
    ans  = name + bytes.fromhex("000180010000001e0004") + bytes.fromhex("c0a808d4")
    hdr  = bytes.fromhex("0000858000000000000000010000")
    pkt  = Ether(dst=q_mac, src="MAC_22") / IP(src="192.168.8.212", dst=q_ip, proto=17) / UDP(sport=5353, dport=5353) / Raw(load=hdr + ans)
    sendp(pkt, iface=IFACE, verbose=0)
    log("mDNS-REPLY nokiadevice.local A 192.168.8.212 -> %s (%s)" % (q_ip, q_mac))

names = list(conf.ifaces.keys()); IFACE = None
for n in names:
    if str(getattr(conf.ifaces[n], "ip", "")).startswith("192.168.8"):
        IFACE = n; break
if not IFACE:
    log("no 8.x iface - aborting"); sys.exit(1)
log("sniff iface: " + str(getattr(conf.ifaces[IFACE], "name", IFACE)))

PHONE = "192.168.8.213"
WATCH_IPS = ("192.168.8.212", "192.168.8.193")
last = {}; lastreply = {}
def prd(pkt):
    ts = time.strftime("%H:%M:%S")
    try:
        if pkt.haslayer("UDP") and pkt["UDP"].dport == 5353:
            payload = bytes(pkt["UDP"].payload)
            src = pkt["IP"].src if "IP" in pkt else "?"
            srcmac = pkt["Ether"].src.lower() if "Ether" in pkt else ""
            flags = int.from_bytes(payload[2:4], "big") if len(payload) >= 4 else -1
            log("%s mDNS %s q=%s" % (ts, src, payload[:14].hex()))
            is_query = (flags & 0x8000) == 0
            self_host = (src == "192.168.8.212" or srcmac == "MAC_22")
            if is_query and not self_host and b"nokiadevice" in payload:
                now = time.time()
                if now - lastreply.get(src, 0) > 5:
                    lastreply[src] = now
                    mdns_reply(pkt["Ether"].src, src)
        if pkt.haslayer("TCP"):
            ip = pkt["IP"]
            if ip.src == PHONE or ip.dst in WATCH_IPS:
                key = (ip.src, int(pkt["TCP"].sport), ip.dst, int(pkt["TCP"].dport))
                now = time.time()
                if key not in last or now - last[key] > 8:
                    last[key] = now
                    log("%s TCP %s:%d -> %s:%d %s" % (ts, ip.src, key[1], ip.dst, key[3], pkt["TCP"].flags))
        raw = bytes(pkt)
        if len(raw) > 14 and raw[12:14] == b"\x89\x3a":
            log("%s 893a src=%s len=%d tail=%s" % (ts, raw[6:12].hex(), len(raw), raw[24:90].hex()))
    except Exception:
        pass

log("v4 sniff start (8 min); watching phone " + PHONE)
sniff(iface=IFACE, timeout=480, prn=prd, store=0)
log("v4 sniff end")
log("DONE")

