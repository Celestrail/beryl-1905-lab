"""Where did 193 land after latching onto the PC's forged Nokia root?
 - UI (try every candidate IP): workMode, root_info (pointing at PC?), beacon_detail,
   the SSID it now serves, isOnline of ALCLB2PC0001
 - Beryl side: is 193 present on br-lan now? (leases/neigh)
 - 15s cable peek on I219-V: is 193 quiet (latched) or still broadcasting"""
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

# 1) Beryl side first (fast)
b = BerylSSH()
rc,out,_ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' | awk '{print $3,$4}' || echo NO-193", timeout=15)
print("Beryl 193 leases (mac ip):", out.strip() or "(none - 193 off Beryl LAN)")
rc,out,_ = b.run("ip neigh | grep -i '8f:a9' | head -4 || echo NO-NEIGH", timeout=15)
print("Beryl 193 neigh:", out.strip() or "(none)")
b.close()

# 2) 193 UI on candidate IPs
print("\n--- 193 UI probes ---")
hits = []
for h in ["192.168.18.1","192.168.18.193","192.168.18.100","192.168.8.193","192.168.8.199"]:
    n = Beacon2(h,"admin",P)
    try:
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            wl = n.get("wlan_config_status_web_app.cgi")
            ssid = wl.get("ssid") or (wl.get("wlan_list") or [{}])
            hits.append((h,wm,ms.get("root_info"),ms.get("beacon_detail"),json.dumps(ssid)[:200]))
            print("  %s : workMode=%s" % (h,wm))
            print("    root_info:", json.dumps(ms.get("root_info")))
            print("    beacons:", json.dumps(ms.get("beacon_detail"))[:300])
            print("    ssid-ish:", json.dumps(ssid)[:200])
            break
    except Exception:
        pass
if not hits:
    print("  (193 UI unreachable on all candidates - it may have lost its mgmt address after reconfig)")

# 3) 15s cable peek
names = list(conf.ifaces.keys())
pick = next((n for n in names if str(getattr(conf.ifaces[n],"name",""))=="Ethernet 4"), None)
if pick:
    pkts = sniff(iface=pick, timeout=15, store=True)
    h1=b"\xac\x8f\xa9\xfa\x82\x61"; h5=b"\xac\x8f\xa9\xfa\x82\x65"
    et193={}
    for p in pkts:
        raw=bytes(p)
        if len(raw)>=14 and (h1 in raw or h5 in raw):
            et=int.from_bytes(raw[12:14],"big")
            et193[et]=et193.get(et,0)+1
    print("\n15s cable - 193 frames by ethertype:",
          {("1905" if k==0x893a else "IPv4" if k==0x0800 else "IPv6" if k==0x86dd else "ARP" if k==0x0806 else hex(k)):v for k,v in et193.items()} or "(silent - latched, not broadcasting)")
print("DONE")

