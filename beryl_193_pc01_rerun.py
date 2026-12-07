"""NOKIA-PC01 BSGS blast (CLEAN frames, no serial corruption) running CONCURRENTLY
with the privileged-login reconnect sequence on 193.

Blast: 240s @2/s from Wi-Fi 2 (MAC_22) onto Beryl br-lan:
  77-byte BSGS frame, root-claim serial = ALCLB2PC0001, PC table entry detected
  (0x01), backhaul MAC field = Wi-Fi 2 MAC. IDENTICAL frames (round-5 shape).

Reconnect sequence (L1 privileged session, per user instruction):
  t+10s  L1 login
  t+15s  POST restart_ha_services (act=restartHA)      <- service-level re-trigger
  t+30s  GET  whw_zerotouchonb_status_app?gmode=start   <- now that PC entry exists
  t+45s  GET  ?gmode=poll x3
  t+120s if PC entry still NotDetected: Beryl-side flap of 193's bridge port
         (swconfig if managed; else skip and report) -> physical 'reconnect to network'
  then poll every 10s: 193 PC entry state / is_rgw / root_info + Beryl i1905d

Log: beryl_193_pc01_rerun.log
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
UA = "Dalvik/2.1.0 (Android 16)"
PC_SRN = b"ALCLB2PC0001"
WIFI2 = "MAC_22"

LOG = open(os.path.join(os.getcwd(), "beryl_193_pc01_rerun.log"), "w", buffering=1)
def out(m):
    line = datetime.datetime.now().strftime("%H:%M:%S") + " " + m
    print(line, flush=True)
    LOG.write(line + "\n")

# ---------------- BSGS frame (clean, round-5 exact) ----------------
base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
assert len(base) == 77
base[24:36] = PC_SRN                  # root-claim serial = PC (UNCHANGED per frame)
base[50]    = 0x01                   # PC table entry: detected
base[68:74] = bytes.fromhex("bcfd0c4f241e")
FRAME = bytes(base)
assert FRAME[24:36] == PC_SRN, "serial region must stay intact"

names = list(conf.ifaces.keys())
pick = next((g for g in names if str(getattr(conf.ifaces[g], "ip", "")).startswith("192.168.8.2")), None)
out("blast iface: %s" % (conf.ifaces[pick].name if pick else "NONE - ABORT"))
if not pick:
    sys.exit(1)

BLAST_SEC = 240
stop = time.time() + BLAST_SEC
def blast():
    n = 0
    while time.time() < stop:
        sendp(Ether(dst="MAC_03", src=WIFI2, type=0x893a) / Raw(load=FRAME), iface=pick)
        n += 2
        time.sleep(0.5)
    out("blast complete: %d frames sent over %ds" % (n, BLAST_SEC))
bt = threading.Thread(target=blast, daemon=True)
bt.start()
out("blast STARTED (clean frames, no rotation) - %d min" % (BLAST_SEC // 60))

# ---------------- L1 helpers ----------------
import requests, urllib3
urllib3.disable_warnings()
def l1(host="192.168.8.193"):
    s = requests.Session(); s.verify = False
    s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                      "Content-Type": "application/x-www-form-urlencoded"})
    B = "https://" + host
    s.get(B + "/login_app.cgi?chk", timeout=8)
    r = s.post(B + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % P, timeout=8)
    sc = r.headers.get("Set-Cookie", "")
    pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
    s.headers["Cookie"] = "; ".join(x for x in pairs if not x.startswith("err="))
    return s, B

def pc_entry(s, B):
    try:
        j = json.loads(s.get(B + "/mesh_status_web_app.cgi", timeout=8).text)
        for e in (j.get("beacon_detail") or []):
            if e.get("SerialNumber") == "ALCLB2PC0001":
                return json.dumps(e)
        return "(no PC entry)"
    except Exception as ex:
        return "ERR " + str(ex)[:40]

def isrgw(s, B):
    try:
        return json.dumps(json.loads(s.get(B + "/mesh_status_web_app.cgi", timeout=8).text).get("is_rgwSerialNo"))
    except Exception:
        return "(UI down - booting?)"

b = BerylSSH()
def r1(c, t=20):
    rc, o, e = b.run(c, t)
    return (o or "").strip()

def b193():
    return r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -3") or "(none)"

# ---------------- reconnect sequence ----------------
time.sleep(10)
s, B = l1()
out("L1 login OK, cookie: " + s.headers.get("Cookie", "")[:50])

# firmware stripped restart_ha / reboot_app (404) - use the onboarding writer
r = s.post(B + "/whw_onboarding_app.cgi", data="act=ConfigOnBoardFlag&onboardNew=0", timeout=10)
out("whw_onboarding_app onboardNew=0 (un-finalize, force re-attach) -> %s | %s" % (r.status_code, r.text[:120]))
time.sleep(6)
r = s.post(B + "/whw_zerotouchonb_app.cgi", data="act=AddBeacon&BeaconSrn=ALCLB2PC0001", timeout=10)
out("AddBeacon PC0001 (re-touch table entry under blast) -> %s | %s" % (r.status_code, r.text[:120]))
time.sleep(4)

r = s.get(B + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=10)
out("gmode=start -> %s | %s" % (r.status_code, r.text[:120]))
time.sleep(5)
for i in range(3):
    r = s.get(B + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=10)
    out("gmode=poll%d -> %s | %s" % (i + 1, r.status_code, r.text[:120].replace("\n", " ")))
    time.sleep(4)

out("PC entry now: " + pc_entry(s, B))
out("is_rgw now:   " + isrgw(s, B))

# ---------------- poll + Beryl flap if needed ----------------
flapped = False
for i in range(22):  # ~220s
    time.sleep(10)
    st = pc_entry(s, B)
    iw = isrgw(s, B)
    bry = b193()
    out("poll%02d | PC=%s | is_rgw=%s | Beryl1905=%s" % (i + 1, st[:90], iw[:60], bry[:100]))
    if "Detected" in st or "Connected" in st:
        out(">>> PC ENTRY LATCHED - watching root cede")
    if not flapped and i == 11:  # ~t+120s, still not detected?
        if "NotDetected" in st:
            out(">>> still NotDetected -> trying Beryl-side port flap of 193's br-lan port")
            sw = r1("swconfig show 2>/dev/null | head -25")
            if sw:
                out("swconfig available:\n" + sw[:500])
                # find the port carrying 193's MAC
                for port in range(1, 9):
                    info = r1("swconfig dev switch0 port %d info 2>/dev/null" % port)
                    if "MAC_17" in info.lower() or "82:61" in info:
                        out("port %d = 193 (link %s)" % (port, info[:100]))
                        r1("swconfig dev switch0 port %d set link 0" % port, 10)
                        time.sleep(4)
                        r1("swconfig dev switch0 port %d set link 1" % port, 10)
                        flapped = True
                        out("FLAPPED port %d (down 4s -> up): 193 re-scanning on link-up" % port)
                        break
                if not flapped:
                    out("could not map 193 to a swconfig port - no flap; continuing blast")
            else:
                out("no swconfig (unmanaged DSA) - no Beryl-side flap possible; continuing blast")

time.sleep(5)
out("=== FINAL ===")
out("PC entry: " + pc_entry(s, B))
out("is_rgw:   " + isrgw(s, B))
try:
    j = json.loads(s.get(B + "/mesh_status_web_app.cgi", timeout=8).text)
    out("root_info: " + json.dumps(j.get("root_info")))
except Exception:
    out("root_info: (UI down)")
out("Beryl i1905d re 193: " + b193())
out("Beryl agents: " + r1("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -o 'Agents connected[^}]*'"))
bt.join()
out("DONE")


