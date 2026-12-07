"""Give 193 the 'NOKIA-PC01' BSGS root it wants:
 1) read 193 UI (is_rgw/root_info/beacon_detail/BackhaulStatus) BEFORE
 2) add PC entry into 193's table with the WI-FI MAC MAC_22
    (JSON SerialNumber+MACAddress shape - the only one that persisted)
 3) blast NOKIA-PC01 BSGS root-claim beacons FROM WI-FI 2 onto Beryl br-lan
    (89-3A mcast, root-claim serial ALCLB2PC0001, MAC field = Wi-Fi 2 MAC)
    for 60s while capturing the segment (delivery + 193's reaction)
 4) read 193 UI AFTER: did root_info flip to ALCLB2PC0001? is_rgw cleared?
 5) Beryl i1905d: did 193 emit 0x0007 during the window?
"""
import os, sys, time, json, threading, random
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()
def r1(c, t=20):
    rc, o, e = b.run(c, t); return (o or "").strip()

WIFI2_MAC = "MAC_22"
PC_SRN = "ALCLB2PC0001"

# ---- 1) BEFORE state on 193 ----
n = Beacon2("192.168.8.193", "admin", P)
ok = n.login()
print("193 login:", "OK" if ok else "FAIL")
def ui():
    try:
        return n.get("mesh_status_web_app.cgi")
    except Exception as ex:
        return {"_err": str(ex)[:60]}
st = ui() if ok else {}
print("BEFORE is_rgw:", json.dumps(st.get("is_rgwSerialNo")))
print("BEFORE root_info:", json.dumps(st.get("root_info")))
det = st.get("beacon_detail") or []
for e in det:
    print("  beacon_detail:", json.dumps(e)[:160])

# ---- 2) add PC entry with WI-FI MAC (JSON shape that persists) ----
if ok:
    try:
        r = n.s.post(n.base + "/mesh_web_app.cgi?add",
                    data="csrf_token=%s&SerialNumber=%s&MACAddress=%s" %
                         (n.token, PC_SRN, WIFI2_MAC), timeout=15)
        print("ADD PC entry (Wi-Fi MAC) ->", r.status_code, r.text.strip()[:100])
    except Exception as ex:
        print("ADD ERR", str(ex)[:60])
    time.sleep(2)
    st = ui()
    pc_entries = [e for e in (st.get("beacon_detail") or []) if e.get("SerialNumber") == PC_SRN]
    print("PC entries now:", json.dumps(pc_entries)[:200])

# ---- 3) BSGS blast from WI-FI 2 ----
from scapy.all import conf, sendp, sniff, Ether, Raw
names = list(conf.ifaces.keys())
pick = next((g for g in names if str(getattr(conf.ifaces[g], "ip", "")).startswith("192.168.8.2")), None)
print("\nblast iface guid:", pick, "->", conf.ifaces[pick].name if pick else "?")
if not pick:
    print("no Wi-Fi 2 iface - abort blast")
    sys.exit(0)

base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
assert len(base) == 77
base[24:36] = PC_SRN.encode()          # PC claims root
base[50]    = 0x01                     # PC table entry: detected
base[68:74] = bytes.fromhex("bcfd0c4f241e")  # backhaul MAC = Wi-Fi 2 MAC

counter = [0x44, 0x18, 0xa9, 0x86]
cap = {"pkts": []}
def capture():
    cap["pkts"] = sniff(iface=pick, timeout=65, store=True)
t = threading.Thread(target=capture); t.start()

for sec in range(60):
    counter[0] = (counter[0] + 1) & 0xFF
    for _ in range(2):
        f = bytearray(base)
        f[28:32] = bytes(counter)
        pkt = (Ether(dst="MAC_03", src=WIFI2_MAC, type=0x893a) /
               Raw(load=bytes(f)))
        sendp(pkt, iface=pick)
    if sec % 15 == 14:
        print("burst %ds out" % (sec + 1))
time.sleep(1)
t.join()

ours = 0; theirs = []; theirtypes = {}
for p in cap["pkts"]:
    raw = bytes(p)
    if len(raw) < 14:
        continue
    if int.from_bytes(raw[12:14], "big") != 0x893a:
        continue
    src = raw[6:12]
    if src == bytes.fromhex("bcfd0c4f241e"):
        ours += 1
    elif src == bytes.fromhex("ac8fa9fa8261"):
        body = raw[14:]
        mtype = int.from_bytes(body[2:4], "big") if len(body) > 4 else 0
        theirtypes[mtype] = theirtypes.get(mtype, 0) + 1
        if mtype == 0x0004 and len(body) == 77:
            theirs.append(body)
print("\nOUR BSGS beacons on wire: %d (%s)" % (ours, "DELIVERY OK" if ours else "NONE"))
print("193 89-3A types seen:", {("0x%04x" % k): v for k, v in sorted(theirtypes.items())})
if theirs:
    last = theirs[-1]
    print("193 LAST beacon root-claim serial:", last[24:36].decode(errors="replace"))
    print("193 LAST beacon PC-entry status byte:", ("0x%02x" % last[50]) if len(last) > 50 else "?")
    print("193 last hex:", last.hex(" "))
pcroot = [x for x in theirs if x[24:36] == PC_SRN.encode()]
print("193 beacons claiming PC-as-root:", len(pcroot))

# ---- 4) AFTER state on 193 ----
time.sleep(3)
n2 = Beacon2("192.168.8.193", "admin", P)
if n2.login():
    st2 = n2.get("mesh_status_web_app.cgi")
    print("\nAFTER is_rgw:", json.dumps(st2.get("is_rgwSerialNo")))
    print("AFTER root_info:", json.dumps(st2.get("root_info")))
    for e in (st2.get("beacon_detail") or []):
        if e.get("SerialNumber") == PC_SRN:
            print("AFTER PC entry:", json.dumps(e)[:200])
else:
    print("\nAFTER: 193 UI unreachable")

# ---- 5) Beryl i1905d ----
print("\nBeryl i1905d re 193:")
ev = r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -6")
print(ev or "(still nothing - 193 has not spoken 1905 to Beryl)")
print("DONE")


