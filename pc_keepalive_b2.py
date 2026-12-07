"""Corrected Beryl-segment keepalive:
 - beacon MAC field = PC Wi-Fi MAC (consistent with the real L2 src on the blast iface)
 - delivery check fixed: search 'ALCLB2PC0001'
 - also dump 193's frames on the br-lan segment (are they 89-3A? what do they carry?)
 - 4 min, early-exit on PC-entry online / 193 0x0007 search / Beryl autoconfig / conn_map / wps3"""
import os, sys, time, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
from scapy.all import conf, sendp, sniff, Ether, Raw
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

names = list(conf.ifaces.keys())
wifi = next((n for n in names if str(getattr(conf.ifaces[n],"ip","")).startswith("192.168.8")), None)
if not wifi:
    print("no 192.168.8.x Wi-Fi iface"); sys.exit(0)
wmac = str(getattr(conf.ifaces[wifi], "mac", "")).lower()
print("blast iface:", conf.ifaces[wifi].name, "MAC:", wmac, "beacon MAC field set to this")

base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
assert len(base) == 77
base[24:36] = b"ALCLB2PC0001"
base[50]     = 0x01
base[68:74]  = bytes.fromhex(wmac.replace(":",""))
print("payload:", bytes(base).hex(" "))
pkt = Ether(dst="MAC_03", type=0x893a) / Raw(load=bytes(base))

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
wire_done = False
while time.time() < stop:
    for _ in range(2):
        sendp(pkt, iface=wifi)
        time.sleep(1.0)
    if not wire_done:
        # delivery + 193-on-segment inspection
        chk = sniff(iface=wifi, timeout=8, store=True)
        h1 = b"\xac\x8f\xa9\xfa\x82\x61"
        ours = [p for p in chk if b"ALCLB2PC0001" in bytes(p)]
        theirs893a = []
        for p in chk:
            raw = bytes(p)
            if len(raw) < 14: continue
            if h1 in raw:
                et = int.from_bytes(raw[12:14], "big")
                if et == 0x893a:
                    theirs893a.append(raw[14:14+77])
        print("WIRE: our ALCLB2PC0001 frames on segment=%d (delivery %s)"
              % (len(ours), "CONFIRMED" if ours else "STILL NOT ON WIRE"))
        if theirs893a:
            print("193 89-3A on br-lan segment: %d frame(s)" % len(theirs893a))
            for t in theirs893a[:3]:
                print("   193: " + t.hex(" ")[:120])
                print("        " + "".join(chr(c) if 32<=c<127 else "." for c in t[:48]))
        else:
            print("193 89-3A on br-lan segment: NONE (its frames here are non-1905)")
        wire_done = True
    time.sleep(22)
    f   = (b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines() or ["0"])[-1]
    s07 = (b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines() or ["0"])[-1]
    s08 = (b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0008' 2>/dev/null || echo 0", timeout=15)[1].strip().splitlines() or ["0"])[-1]
    cm  = (b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -aci 'ac:8f:a9' || echo 0", timeout=30)[1].strip().splitlines() or ["0"])[-1]
    wl  = gl_wl()
    pc, root = q193()
    st = pc[0] if pc else {}
    online = st.get("isOnline")
    third = len(wl) > 2
    print("[tick] i1905d193=%s search=%s resp=%s conn_map=%s wps=%d | PCentry online=%s %s | root=%s"
          % (f, s07, s08, cm, len(wl), online, st.get("OnboardStatus"),
             (root[0].get("OnboardStatus","?")+"/"+root[0].get("RootMacAddress","?") if root else "?")))
    if int(cm or 0) > 0 or int(s08 or 0) > 0 or third or online in ("1",1):
        print("\n>>> EVENT: PC online=%s, 193 search/resp/adopt fired" % online)
        rc,out,_ = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | tail -8", timeout=15)
        print(out.strip()[:400])
        break
b.close()
print("END wpslist:", gl_wl())
print("DONE")


