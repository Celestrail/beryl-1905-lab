"""Pre-keepalive probes:
 1) 193's WLAN config: what SSID(s) it now serves (reconfigured-to value), security
 2) Beryl: which interfaces i1905d actually listens on (RX from 195 came in on 'eth1')
 3) br-lan capture from PC Wi-Fi: is 193 STILL emitting BSGS/1905 on Beryl's segment now?"""
import os, sys, re, json, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

n = Beacon2("192.168.8.193","admin",P)
try:
    if n.login():
        wl = n.get("wlan_config_status_web_app.cgi")
        s = json.dumps(wl)
        print("193 wlan_config keys:", list(wl.keys())[:20] if isinstance(wl,dict) else type(wl))
        ssidhits = re.findall(r'"ssid"\s*:\s*"([^"]{0,40})"', s)
        print("193 SSIDs now:", ssidhits or "(no ssid field found)")
        for k in ("wlan_list","guest_list","ssid_2g","ssid_5g","ap_ssid","SSID"):
            if k in s:
                m = re.findall(r'"%s"\s*:\s*([^{"]{0,120})' % re.escape(k), s)
                print("  %s ->" % k, m[:3])
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        print("193 workMode:", wm)
except Exception as ex:
    print("193 wlan read ERR:", str(ex)[:80])

b = BerylSSH()
rc,out,_ = b.run("ubus call i1905d get_status 2>/dev/null | head -c 800", timeout=20)
print("\ni1905d get_status:", out.strip() or "(empty - try method list)")
rc,out,_ = b.run("ubus call i1905d help 2>&1 | head -c 400", timeout=20)
print("i1905d methods:", out.strip())
rc,out,_ = b.run("ubus avp 2>/dev/null | head -5; ls /proc/net/ | head; cat /proc/net/raw 2>/dev/null | head -5", timeout=15)
print("raw sockets on Beryl:", out.strip()[:300])
rc,out,_ = b.run("grep -rn 'ifname\\|iface\\|listen' /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua 2>/dev/null | head; strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'eth|br-lan|ra0|listen' | head", timeout=20)
print("i1905d iface hints:", out.strip() or "(compiled - iface set in gl-mesh UCI or init)")
rc,out,_ = b.run("cat /etc/config/gl-mesh | head -20", timeout=10)
print("gl-mesh config:", out.strip())
b.close()

# br-lan capture from PC Wi-Fi (same segment as 193 now)
from scapy.all import conf, sniff
names = list(conf.ifaces.keys())
pick = next((x for x in names if str(getattr(conf.ifaces[x],"ip","")).startswith("192.168.8")), None)
print("\ncapturing br-lan segment via PC Wi-Fi (%s) 30s..." % pick)
pkts = sniff(iface=pick, timeout=30, store=True)
h1 = b"\xac\x8f\xa9\xfa\x82\x61"
et193 = {}
for p in pkts:
    raw = bytes(p)
    if len(raw) >= 14 and h1 in raw:
        et = int.from_bytes(raw[12:14], "big")
        et193[et] = et193.get(et, 0) + 1
print("193 frames on br-lan segment:", et193 or "(NONE - 193 quiet on Beryl segment, or not reaching this L2)")
print("DONE")

