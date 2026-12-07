"""BSGS NOKIA-PC01 run #3 - delivery-verified, counter-rotating, dual-session reads.
Phase A: Beacon2 WEB login on 193 (is_rgw, root_info, PC entry) - BEFORE
Phase B: start Wi-Fi2 capture thread (verify OUR 89-3a reach br-lan)
Phase C: blast 180s, counter rotating at payload[18:22] (native-style),
         mid-blast: L1 login + ConfigOnBoardFlag=0 + AddBeacon + zerotouch start/poll
Phase D: after blast - count OUR frames on br-lan (DELIVERY verdict),
         193 PC entry via WEB session (MAC field filled?), Beryl swconfig/port-isolation
"""
import os, sys, time, json, threading, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
from scapy.all import conf, sendp, sniff, Ether, Raw

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
WIFI2 = "MAC_22"
PC_SRN = "ALCLB2PC0001"
LOG = open(os.path.join(os.getcwd(), "beryl_193_pc01_r3.log"), "w", buffering=1)
def out(m):
    line = datetime.datetime.now().strftime("%H:%M:%S") + " " + m
    print(line, flush=True); LOG.write(line + "\n")

def web193():
    n = Beacon2("192.168.8.193", "admin", P)
    if not n.login():
        return None
    try:
        return n.get("mesh_status_web_app.cgi")
    except Exception:
        return None

# ---------- A) BEFORE ----------
st = web193()
if st:
    out("WEB UI OK")
    out("is_rgw: " + json.dumps(st.get("is_rgwSerialNo")))
    out("root_info: " + json.dumps(st.get("root_info")))
    for e in (st.get("beacon_detail") or []):
        out("beacon: " + json.dumps(e)[:150])
else:
    out("!! WEB UI DOWN - 193 really rebooting/still down; wait & proceed")

# ---------- B) capture + C) blast ----------
names = list(conf.ifaces.keys())
pick = next((g for g in names if str(getattr(conf.ifaces[g], "ip", "")).startswith("192.168.8.2")), None)
out("blast/cap iface: " + (conf.ifaces[pick].name if pick else "NONE"))
if not pick:
    sys.exit(1)

base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c4c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
base[24:36] = PC_SRN.encode(); base[50] = 0x01; base[68:74] = bytes.fromhex("bcfd0c4f241e")

counter = [0x44, 0x18, 0xA9, 0x86]
BLAST = 180
stop = time.time() + BLAST
cap = {"pkts": []}
def capture():
    cap["pkts"] = sniff(iface=pick, timeout=BLAST + 10, store=True)
ct = threading.Thread(target=capture, daemon=True); ct.start()

sent = 0
while time.time() < stop:
    counter[3] = (counter[3] + 1) & 0xFF          # rotate native 4-byte counter
    f = bytearray(base); f[18:22] = bytes(counter)
    for _ in range(2):
        sendp(Ether(dst="MAC_03", src=WIFI2, type=0x893a) / Raw(load=bytes(f)), iface=pick)
    sent += 2
    time.sleep(0.5)
out("blast done: %d frames sent" % sent)

# L1 reconnect mid-blast already happened last run; re-fire quickly now (blast tail still going)
import requests, urllib3
urllib3.disable_warnings()
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": "Dalvik/2.1.0 (Android 16)", "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded"})
B = "https://192.168.8.193"
ok_l1 = False
try:
    s.get(B + "/login_app.cgi?chk", timeout=6)
    r = s.post(B + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % P, timeout=6)
    pairs = [x.split(";")[0].strip() for x in r.headers.get("Set-Cookie", "").split(",") if "=" in x.split(";")[0]]
    s.headers["Cookie"] = "; ".join(x for x in pairs if not x.startswith("err="))
    ok_l1 = True
except Exception as e:
    out("L1 login fail (193 UI down?): " + str(e)[:50])
if ok_l1:
    r = s.post(B + "/whw_onboarding_app.cgi", data="act=ConfigOnBoardFlag&onboardNew=0", timeout=8)
    out("ConfigOnBoardFlag=0 -> " + r.text[:80].replace("\n", " "))
    r = s.get(B + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=8)
    out("zt start -> " + r.text[:80].replace("\n", " "))
    for i in range(2):
        r = s.get(B + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=8)
        out("zt poll%d -> " % (i + 1) + r.text[:140].replace("\n", " "))
    r = s.post(B + "/whw_onboarding_app.cgi", data="act=ConfigOnBoardFlag&onboardNew=3", timeout=8)
    out("ConfigOnBoardFlag=3 (re-finalize) -> " + r.text[:80].replace("\n", " "))

# ---------- D) delivery + AFTER ----------
time.sleep(8)
ct.join(timeout=5)
ours = 0; their89 = 0; their_types = {}
for p in cap["pkts"]:
    raw = bytes(p)
    if len(raw) < 14 or int.from_bytes(raw[12:14], "big") != 0x893a:
        continue
    src = raw[6:12]
    if src == bytes.fromhex("bcfd0c4f241e"):
        ours += 1
    elif src == bytes.fromhex("ac8fa9fa8261"):
        their89 += 1
        body = raw[14:]
        mt = int.from_bytes(body[2:4], "big") if len(body) > 4 else 0
        their_types[mt] = their_types.get(mt, 0) + 1
out("DELIVERY: our 893a on br-lan = %d frames (%s)" % (ours, "CONFIRMED" if ours else "NOT ON SEGMENT"))
out("193 893a on br-lan: %d | types: %s" % (their89, {hex(k): v for k, v in sorted(their_types.items())}))

st2 = web193()
if st2:
    out("AFTER is_rgw: " + json.dumps(st2.get("is_rgwSerialNo")))
    out("AFTER root_info: " + json.dumps(st2.get("root_info")))
    for e in (st2.get("beacon_detail") or []):
        if e.get("SerialNumber") == PC_SRN:
            out("AFTER PC entry: " + json.dumps(e))
else:
    out("AFTER: web UI still down")

b = BerylSSH()
def r1(c, t=25):
    rc, o, e = b.run(c, t); return (o or "").strip()
out("=== Beryl swconfig? ===")
out(r1("swconfig show 2>&1 | head -8") or "(no swconfig)")
out("=== Beryl port isolation / br-lan ===")
out(r1("uci show 2>/dev/null | grep -iE 'port_isolation|isolat' | head -5") or "(no isolation key in uci)")
out(r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -4") or "i1905d: (still nothing from 193)")
out("agents: " + r1("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -o 'Agents connected[^}]*'"))
out("DONE")


