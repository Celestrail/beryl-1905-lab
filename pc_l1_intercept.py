"""PC-side Nokia L1 interceptor:
 - TCP listeners on 80/443/8099 logging connections + payload heads
 - scapy sniff on Beryl Wi-Fi: mDNS (udp 5353) + 89-3A + any TCP to PC's MAC
   from the phone (src 2e:61:c6 / MAC_31 or 192.168.8.153)
Runs 8 min, logs everything with timestamps.
"""
import os, sys, socket, threading, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
os.environ["PATH"] = os.environ.get("PATH", "") + ";C:\\Program Files\\Npcap\\W64"
sys.path.insert(0, os.getcwd())

LOG = open(os.path.join(os.getcwd(), "pc_l1_capture.log"), "w", buffering=1)

def log(msg):
    print(msg)
    LOG.write(msg + "\n")

conns = []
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
        t0 = time.time()
        def read_loop(conn):
            buf = b""
            conn.settimeout(3.0)
            try:
                while time.time() - t0 < 90:
                    try:
                        d = conn.recv(4096)
                    except socket.timeout:
                        continue
                    if not d: break
                    buf += d
                    log("  TCP%d rx %s (total %d): %s" % (port, addr, len(buf), d[:120]))
                    if len(buf) > 200000: break
                    try:
                        conn.sendall(b'{"result":0,"reason":0}')  # keep it talking
                    except Exception:
                        break
            except Exception as e:
                log("  TCP%d loop end: %s" % (port, str(e)[:60]))
            finally:
                log("  TCP%d closed from %s, %d bytes seen" % (port, addr[0], len(buf)))
        threading.Thread(target=read_loop, args=(c,), daemon=True).start()

for p in (80, 443, 8099):
    threading.Thread(target=tcp_server, args=(p,), daemon=True).start()

# wire sniff
from scapy.all import conf, sniff
names = list(conf.ifaces.keys())
pick = None
for n in names:
    ip = str(getattr(conf.ifaces[n], "ip", ""))
    if ip.startswith("192.168.8"):
        pick = n; break
if not pick:
    log("no 8.x iface - aborting sniff"); sys.exit(1)
log("sniff iface: %s" % conf.ifaces[pick].name if hasattr(conf.ifaces[pick], "name") else pick)

events = []
def prd(pkt):
    try:
        if pkt.haslayer("UDP") and pkt["UDP"].dport == 5353:
            src = pkt["IP"].src if "IP" in pkt else "?"
            try:
                payload = bytes(pkt["UDP"].payload)[:120]
            except Exception:
                payload = b""
            events.append(time.strftime("%H:%M:%S") + " mDNS %s udp%d payload=%s" % (src, pkt["UDP"].dport, payload.hex()))
            if len(events) < 400 or len(events) % 5 == 0:
                log(events[-1])
        elif pkt.haslayer("TCP"):
            ip = pkt["IP"]
            if ip.src in ("192.168.8.153",) or (pkt.haslayer("IP") and ip.dst in ("192.168.8.212", "192.168.8.227")):
                events.append(time.strftime("%H:%M:%S") + " TCP %s:%d -> %s:%d flags=%s" %
                               (ip.src, pkt["TCP"].sport, ip.dst, pkt["TCP"].dport, pkt["TCP"].flags))
                if len(events) % 10 == 0:
                    log(events[-1])
        # 89-3A
        try:
            raw = bytes(pkt)
            if raw[12:14] == b"\x89\x3a" or b"\x89\x3a" in raw[:40]:
                payload = raw[24:90].hex() if len(raw) > 24 else raw.hex()
                events.append(time.strftime("%H:%M:%S") + " 893a len=%d tail=%s" % (len(raw), payload[:90]))
                log(events[-1])
        except Exception:
            pass
    except Exception:
        pass

log("sniff start (8 min)")
sniff(iface=pick, timeout=480, prn=prd, store=0)
log("sniff end; %d notable events" % len(events))
log("DONE")

