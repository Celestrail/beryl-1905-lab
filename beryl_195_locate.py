"""Locate 195 after user's manual config: sweep 18.x from PC, check Beryl ARP/leases/wifi for e0:1f:2b,
check 195 SSID presence, and try 18.1 http (maybe it switched to http or a new IP)."""
import os, sys, time, socket, json, re, struct, threading
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")

# ---- PC-side sweep of 192.168.18.0/24 via Ethernet4 (PC is 18.4) ----
def sweep():
    found = []
    def hit(ip):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.15)
            s.connect((ip, 80))   # no packet actually sent by UDP connect
            found.append(ip); s.close()
        except Exception:
            pass
    ips = ["192.168.18.%d" % i for i in range(1, 255)]
    # also a few likely alt OOB IPs
    ips += ["192.168.8.195", "192.168.1.195", "192.168.4.195"]
    # probe with short http HEAD-ish via TCP 80/443 connect to be meaningful
    def probe(ip):
        for port, name in [(80, "http"), (443, "https")]:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.4)
                s.connect((ip, port))
                found.append("%s:%d" % (ip, port))
                s.close()
            except Exception:
                pass
    threads = [threading.Thread(target=probe, args=(ip,)) for ip in ips]
    for t in threads: t.start()
    for t in threads: t.join(12)
    return found

print("== PC sweep (http/https on 18.0/24 + guesses) ==")
t0 = time.time()
hits = sweep()
print("open ports found: %s (%.0fs)" % (sorted(set(hits)), time.time() - t0))

# ---- Beryl-side presence checks ----
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
def run(cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")
print("\n== Beryl-side 195 presence ==")
print("195-block still present:", run("nft list table inet gl_195block 2>/dev/null | head -2 || echo ABSENT"))
print("gl195block boot svc:", run("/etc/init.d/gl195block enabled 2>&1"))
print("ARP for e0:1f:2b:", run("ip -4 neigh show | grep -i '1f:2b\\|195' ; ip -6 neigh show | grep -i '1f:2b' ; echo end-arp"))
print("dnsmasq leases e0:1f:2b / 8.195:", run("grep -aiE 'e0:1f:2b|192.168.8.195' /tmp/.leases/dnsmasq.leases 2>/dev/null; echo end-leases"))
print("br-lan iflink e0:1f:2b:", run("ip link show type bridge 2>/dev/null; for i in br-lan br-guest br-iot; do echo --$i--; ip link show $i 2>/dev/null | head -2; done"))
print("iw station e0:1f:2b:", run("iw station | grep -B4 -i 'e0:1f:2b' | head -20; echo end-iw"))
print("wifi scan NOKIA-*/Jim (last 30s):", run("iw dev wlp1s0 scan 2>/dev/null | grep -aA2 -iE 'NOKIA-B381|NOKIA-8261|Jim' | head -30; echo end-scan"))
print("i1905d last lines:", run("tail -8 /var/log/i1905d.log 2>/dev/null"))
print("i1905d log size + recent 195 hits:", run("wc -l /var/log/i1905d.log; grep -ac 'e0:1f:2b' /var/log/i1905d.log"))
print("crash count / gl-mesh up:", run("grep -ac 'bad argument #2' /var/log/gl-mesh; ubus list | grep -c gl-mesh"))
c.close()

# ---- try https on any discovered 18.x host ----
if any(h.startswith("192.168.18.") and ":443" in h for h in hits):
    import urllib.request, ssl
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    for h in sorted(set(h for h in hits if h.startswith("192.168.18.") and ":443" in h)):
        ip = h.split(":")[0]
        try:
            r = urllib.request.urlopen("https://%s/login_app.cgi?chk" % ip, context=ctx, timeout=8)
            print("\n== %s login_app.cgi?chk ==" % ip)
            print(r.read()[:600])
        except Exception as e:
            print("https %s: %s" % (ip, str(e)[:100]))
print("DONE-LOCATE")

