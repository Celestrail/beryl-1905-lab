"""Interceptor v5 - capture the APK's setup-network push on the NOKIA-PC01 hotspot.
Topology: phone joins NOKIA-PC01 (WPA2/__WPA_KEY__) -> 192.168.137.2, PC gateway 137.1
 (adapter "Local Area Connection* 12"). The app's push lands on PC listeners / hotspot L2.
 - listeners 80/443/8099 on 0.0.0.0 (accepts 137.x + 8.x + 18.x), log payload + TLS SNI
 - sniff HOTSPOT adapter (*12 / 192.168.137.1): mDNS + TCP + 89-3A (phone -> PC push)
 - sniff Wi-Fi 2 (192.168.8.212): nokiadevice mDNS answer + 193 89-3A beacons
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
    try:
        i = 4
        while i + 4 <= len(buf):
            ln = int.from_bytes(buf[i+1:i+3], "big")
            if i + 1 + ln > len(buf): break
            if buf[i] == 0x16:
                j = i + 4
                if j + 4 <= len(buf) and buf[j] == 0x01:
                    plen = int.from_bytes(buf[j+3:j+5], "big")
                    body = buf[j+5:j+5+plen] if j + 5 + plen <= len(buf) else buf[j+5:]
                    if body[:1] == b"\x03" and len(body) > 2:
                        pos = 2 + body[2]
                        alen = int.from_bytes(body[pos:pos+2], "big") if pos + 2 <= len(body) else 0
                        pos += 2
                        if alen:
                            ext = body[pos:pos+alen]; p = 0
                            while p + 4 <= len(ext):
                                et = int.from_bytes(ext[p:p+2], "big")
                                el = int.from_bytes(ext[p+2:p+4], "big")
                                if et == 0:
                                    return ext[p+4:p+4 + max(0, el - 2)].decode(errors="replace")
                                p += 4 + el
            i += 3 + ln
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
                    sni = tls_sni(d)
                    tag = " [TLS SNI=%s]" % sni if sni else ""
                    if now - lastlog > 4 or len(d) < 300:
                        lastlog = now
                        log("  TCP%d rx from %s%s (%d total): %s" % (p2, a[0], tag, len(buf), d[:200]))
                    if len(buf) > 400000: break
                    try:
                        conn.sendall(b'{"result":0,"reason":0}')
                    except Exception:
                        break
            except Exception as e:
                log("  TCP%d end from %s: %s" % (p2, a[0], str(e)[:50]))
            finally:
                log("  TCP%d closed from %s, %d bytes; head: %s" % (p2, a[0], len(buf), buf[:200]))
        threading.Thread(target=rl, args=(c, addr, port), daemon=True).start()

for p in (80, 443, 8099):
    threading.Thread(target=tcp_server, args=(p,), daemon=True).start()

# pick the two sniff adapters: hotspot (*12, ip 137.1) and Wi-Fi 2 (ip 8.212)
byip = {}
for n in conf.ifaces.keys():
    ip = str(getattr(conf.ifaces[n], "ip", ""))
    if ip:
        byip[ip] = n
HS = byip.get("192.168.137.1")
WIFI = byip.get("192.168.8.212")
log("sniff hotspot iface: %s (ip 137.1)" % HS)
log("sniff wifi2 iface: %s (ip 8.212)" % WIFI)

def mdns_reply(iface, src_ip, q_mac, q_ip):
    name = bytes.fromhex("0b6e6b6961646576696365056c6f63616c00")
    ans  = name + b"\x00\x01\x80\x01" + (0x0000001e).to_bytes(4, "big") + b"\x00\x04" + bytes.fromhex("c0a808d4")
    hdr  = b"\x00\x00\x85\x80" + b"\x00" * 8 + b"\x00\x01" + b"\x00\x00" + b"\x00\x01" + b"\x00\x00"
    pkt = Ether(dst=q_mac, src=conf.ifaces[iface].mac if hasattr(conf.ifaces[iface], "mac") else "MAC_22") \
          / IP(src=src_ip, dst=q_ip, proto=17) / UDP(sport=5353, dport=5353) / Raw(load=hdr + ans)
    sendp(pkt, iface=iface, verbose=0)
    log("  mDNS-REPLY nokiadevice.local A 192.168.8.212 -> %s (%s)" % (q_ip, q_mac))

last = {}; lastreply = {}
def make_prd(tag, srcip, reply_src_ip):
    def prd(pkt):
        ts = time.strftime("%H:%M:%S")
        try:
            if pkt.haslayer("UDP") and pkt["UDP"].dport == 5353:
                payload = bytes(pkt["UDP"].payload)
                src = pkt["IP"].src if "IP" in pkt else "?"
                flags = int.from_bytes(payload[2:4], "big") if len(payload) >= 4 else -1
                log("%s %s mDNS %s q=%s" % (ts, tag, src, payload[:14].hex()))
                if (flags & 0x8000) == 0 and src != srcip and b"nokiadevice" in payload:
                    now = time.time()
                    if now - lastreply.get((tag, src), 0) > 5:
                        lastreply[(tag, src)] = now
                        mdns_reply(conf.ifaces[reply_src_ip], reply_src_ip, pkt["Ether"].src, src)
            if pkt.haslayer("TCP"):
                ip = pkt["IP"]
                key = (ip.src, int(pkt["TCP"].sport), ip.dst, int(pkt["TCP"].dport))
                now = time.time()
                if key not in last or now - last[key] > 8:
                    last[key] = now
                    log("%s %s TCP %s:%d -> %s:%d %s" % (ts, tag, ip.src, key[1], ip.dst, key[3], pkt["TCP"].flags))
            raw = bytes(pkt)
            if len(raw) > 14 and raw[12:14] == b"\x89\x3a":
                log("%s %s 893a src=%s len=%d tail=%s" % (ts, tag, raw[6:12].hex(), len(raw), raw[24:90].hex()))
        except Exception:
            pass
    return prd

def run_sniff(iface, tag, srcip, reply_src_ip):
    if not iface:
        log("%s: no iface, skipping" % tag); return
    log("%s sniff start" % tag)
    sniff(iface=iface, timeout=480, prn=make_prd(tag, srcip, iface), store=0)
    log("%s sniff end" % tag)

threads = []
if HS:
    t = threading.Thread(target=run_sniff, args=(HS, "HSOT", "192.168.137.1", HS)); t.start(); threads.append(t)
if WIFI:
    t = threading.Thread(target=run_sniff, args=(WIFI, "WIFI2", "192.168.8.212", WIFI)); t.start(); threads.append(t)

log("v5 capture armed: hotspot(*12)+wifi2, listeners 80/443/8099")
for t in threads:
    t.join()
log("DONE")


