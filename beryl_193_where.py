"""Where is 193 after the uplink->PC move?
 1) Beryl: are 193's .199/.193 leases still alive?
 2) 40s capture on Ethernet 4: ANY frame (any ethertype) with 193 MACs - is it on the cable?
 3) UI probes: 18.1 / 18.193 / 8.193 (workMode + beacon table if reachable)"""
import os, sys, re, time, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

b = BerylSSH()
rc, out, _ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' || echo NO-193-LEASE", timeout=15)
print("Beryl 193 leases:", out.strip())
rc, out, _ = b.run("ip neigh | grep -i '8f:a9' || echo NO-193-NEIGH", timeout=15)
print("Beryl 193 neigh:", out.strip())
b.close()

from scapy.all import conf, sniff
names = list(conf.ifaces.keys())
pick = next((n for n in names if str(getattr(conf.ifaces[n],"name","")) == "Ethernet 4"), None)
print("\ncapturing Ethernet 4 (40s), any frame touching 193 MACs...")
pkts = sniff(iface=pick, timeout=40, store=True)
h1 = b"\xac\x8f\xa9\xfa\x82\x61"; h5 = b"\xac\x8f\xa9\xfa\x82\x65"
hits = 0; by = {}
for p in pkts:
    raw = bytes(p)
    if len(raw) < 14: continue
    if h1 in raw or h5 in raw:
        hits += 1
        et = int.from_bytes(raw[12:14], "big")
        by[et] = by.get(et, 0) + 1
        if hits <= 6:
            print("  sample 0x%04x: %s -> %s | %s" % (et,
                  ":".join("%02x"%x for x in raw[6:12]),
                  ":".join("%02x"%x for x in raw[0:6]),
                  raw[14:14+32].hex(" ")[:64]))
print("total frames:", len(pkts), "| touching 193 MACs:", hits, "| by ethertype:",
      {("1905" if k==0x893a else "IPv6" if k==0x86dd else "IPv4" if k==0x0800 else "ARP" if k==0x0806 else hex(k)): v for k,v in by.items()})

print("\nUI probes:")
for h in ["192.168.18.1", "192.168.18.193", "192.168.8.193", "192.168.8.199"]:
    n = Beacon2(h, "admin", P)
    try:
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            print("  %s : workMode=%s entries=%s root=%s" % (h, wm,
                  json.dumps((ms.get("beaconEntries") or [{}])[0]),
                  json.dumps((ms.get("root_info") or [{}])[0])[:120]))
        else:
            print("  %s : reachable, login failed" % h)
    except Exception as ex:
        print("  %s : unreachable" % h)
print("DONE")

