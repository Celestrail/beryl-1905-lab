"""PC-forge keepalive aimed at Beryl's br-lan segment (193 now cabled into Beryl):
 - blast forged ALCLB2PC0001 root beacon via PC Wi-Fi (192.168.8.212, same L2 as 193)
   every 2s for ~4 min (outer src MAC may be Wi-Fi's real one; detection key = serial)
 - every 30s: 193 UI (PC entry isOnline/root_info), Beryl i1905d (ac:8f:a9 frames,
   0x0007 search, 0x0008 resp, autoconfig), conn_map, GL wpslist 3rd entry
 - early-exit + report on 193 search/adopt or PC-entry flip"""
import os, sys, re, time, json, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sendp, sniff, Ether, Raw
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

# forged root-claim beacon (same 77-byte frame as pc_declare_root5, asserted)
base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
assert len(base) == 77
base[24:36] = b"ALCLB2PC0001"   # PC claims root
base[50]     = 0x01             # PC table-entry flag -> detected
base[68:74]  = bytes.fromhex("e454e86a410e")  # trailing MAC field -> PC I219-V
pkt = Ether(dst="MAC_03", type=0x893a) / Raw(load=bytes(base))

# Wi-Fi iface = Beryl br-lan segment
names = list(conf.ifaces.keys())
wifi = next((n for n in names if str(getattr(conf.ifaces[n],"ip","")).startswith("192.168.8")), None)
print("blast iface:", wifi, conf.ifaces[wifi].name if wifi else "?")
if not wifi:
    sys.exit(0)

# verify delivery: one test frame captured on same iface
test = sniff(iface=wifi, timeout=2, store=True)
print("iface live, %d bg frames" % len(test))

b = BerylSSH()
def q193():
    for _ in range(3):
        n = Beacon2("192.168.8.193","admin",P)
        try:
            if n.login():
                ms = n.get("mesh_status_web_app.cgi")
                det = ms.get("beacon_detail") or []
                pc = [e for e in det if e.get("SerialNumber")=="ALCLB2PC0001"]
                return pc, ms.get("root_info")
        except Exception:
            time.sleep(2)
    return None, None

def gl_wl():
    try:
        import gl_router as G, hashlib
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge", {"username":"root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
        r = G.rpc("call",[sid,"mesh","get_wps_status",{}])
        return [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    except Exception:
        return []

stop = time.time() + 240
first = True
while time.time() < stop:
    for _ in range(2):
        sendp(pkt, iface=wifi)
        time.sleep(1.0)
    time.sleep(28)
    # status
    f   = (b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines() or ["0"])[-1]
    s07 = (b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines() or ["0"])[-1]
    s08 = (b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0008' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines() or ["0"])[-1]
    cm  = (b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -aci 'ac:8f:a9' || echo 0", timeout=30)[1].strip().splitlines() or ["0"])[-1]
    wl  = gl_wl()
    pc, root = q193()
    st = (pc[0] if pc else {})
    online = st.get("isOnline"); onboard = st.get("OnboardStatus")
    third = len(wl) > 2
    print("[tick] 193-on-Beryl: i1905d_frames=%s search_07=%s resp_08=%s conn_map=%s wps_total=%d | PC-entry: online=%s %s | root: %s"
          % (f, s07, s08, cm, len(wl), online, onboard,
             (root[0].get("OnboardStatus","?")+"/"+root[0].get("RootMacAddress","?") if root else "?")))
    if first:
        # one-shot wire check: are our beacons actually reaching br-lan + is 193 beaconing here?
        chk = sniff(iface=wifi, timeout=6, store=True)
        ours = sum(1 for p in chk if b"ALCLB2PC0001" in bytes(p))
        h1 = b"\xac\x8f\xa9\xfa\x82\x61"
        theirs = sum(1 for p in chk if h1 in bytes(p))
        print("      wire: our ALCLPC0001 frames=%d, 193's frames on segment=%d" % (ours, theirs))
        first = False
    if int(cm or 0) > 0 or int(s08 or 0) > 0 or third or online in ("1",1):
        print("\n>>> EVENT: %s" % ("PC ENTRY ONLINE" if online in ("1",1) else "193 SEARCH/RESP/ADOPT"))
        rc,out,_ = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | tail -8", timeout=15)
        print(out.strip()[:500])
        rc,out,_ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'ac:8f:a9' | head -10", timeout=30)
        print(out.strip()[:300])
        break
b.close()
print("END wpslist:", gl_wl())
print("DONE")


