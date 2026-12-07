"""Read 193's current 'searching' beacon precisely:
 - 45s capture on I219-V: hexdump the 406-byte IPv4-broadcast UDP payload (what it wants)
 - any 89-3A too (is it dual-mode now?)
 - UI probe (18.1 / 18.193 / 8.193) for workMode + beacon table when it comes up
 - Beryl lease/neigh recheck"""
import os, sys, re, time, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sniff
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

names = list(conf.ifaces.keys())
pick = next((n for n in names if str(getattr(conf.ifaces[n],"name","")) == "Ethernet 4"), None)
pkts = sniff(iface=pick, timeout=45, store=True)
print("frames:", len(pkts))
udp_dumped = 0; 893a = 0
for p in pkts:
    raw = bytes(p)
    if len(raw) < 14:
        continue
    et = int.from_bytes(raw[12:14], "big")
    if et == 0x0800:
        src = raw[6:12]
        if src == bytes.fromhex("ac8fa9fa8261"):
            # IPv4 header: ip len at 14+2? parse: ihl
            ihl = (raw[14] & 0xf) * 4
            proto = raw[14 + 9]
            if proto == 17:  # UDP
                off = 14 + ihl
                sport, dport, ulen = int.from_bytes(raw[off:off+2],"big"), int.from_bytes(raw[off+2:off+4],"big"), int.from_bytes(raw[off+4:off+6],"big")
                payload = raw[off+8:off+8+ulen-8]
                udp_dumped += 1
                if udp_dumped <= 2:
                    print("\n== UDP broadcast #%d sport=%d dport=%d len=%d ==" % (udp_dumped, sport, dport, ulen))
                    print("HEX  ", payload[:200].hex(" "))
                    print("ASCII " + "".join(chr(c) if 32<=c<127 else "." for c in payload[:200]))
                    # hunt ALCL / serial-like / mode words
                    for m in re.findall(rb"[A-Za-z0-9]{8,}", payload):
                        print("   tok:", m.decode(errors="replace"))
    elif et == 0x893a:
        893a += 1
print("\nUDP broadcasts from 193:", udp_dumped, "| 89-3A frames:", 893a)

# UI
for h in ["192.168.18.1","192.168.18.193","192.168.8.193"]:
    n = Beacon2(h,"admin",P)
    try:
        if n.login():
            print("\nUI UP at", h, "workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            break
    except Exception:
        pass
b = BerylSSH()
rc,out,_ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' | awk '{print $4}' || echo NONE", timeout=15)
print("Beryl 193 lease IPs:", out.strip())
rc,out,_ = b.run("ip neigh | grep -i '8f:a9' | head -4 || echo NO-NEIGH", timeout=15)
print("Beryl 193 neigh:", out.strip())
b.close()
print("DONE")

