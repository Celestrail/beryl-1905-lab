"""Spoof BOTH beacons (193 ALCLB2B28282 + 195 ALCLB2A55934) on Beryl's br-lan wire (Ethernet4),
emitting 89-3A Nokia beacon-topology frames with their REAL serials + root MACs, and poll Beryl
for the wpslist / i1905d / mesh-topology response. 89-3A frames are reconstructed from the
18:38 tails (first ~10 payload bytes zero-filled - best effort; Beryl may ignore them since
its i1905d is ONF-1905, not Nokia-893a). Run: python pc_spoof_beacons.py [seconds]
"""
import os, sys, time, json, threading, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, Ether, Raw, sendp
import gl_router as G

IF_ETH4 = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("Ethernet4 iface:", IF_ETH4)
if not IF_ETH4:
    sys.exit("iface not found")

I1905M = "MAC_03"
FF = "MAC_33"

def s(hexstr):  # 'ALCLB2B28282' -> bytes
    return bytes.fromhex(hexstr)

def serial_hex(sn):
    return sn.encode("ascii").hex()

# ---- reconstructed 89-3A payload tails (from 18:38 capture; prepend 10 zero payload bytes) ----
# 193 = ALCLB2B28282 root MAC MAC_17 ; lists 195(00) self(01) PC0001(00)
P193_TAIL = "36e03005010030a9bea18a0103" \
    "0c" + serial_hex("ALCLB2A55934") + "00" \
    "0c" + serial_hex("ALCLB2B28282") + "01" \
    "0c" + serial_hex("ALCLB2PC0001") + "00" \
    "0100" + "06" + "b28fa9fa8261" + "0000"
# 195 = ALCLB2A55934 root MAC MAC_24 ; lists 195(01) 193(01)
P195_TAIL = "28e030050100221e0a2e620102" \
    "0c" + serial_hex("ALCLB2A55934") + "01" \
    "0c" + serial_hex("ALCLB2B28282") + "01" \
    "0100" + "06" + "e61f2bd1b381" + "000000"

BEACONS = [
    # (label, src_root_mac, 89-3A payload-tail hex)
    ("193", "MAC_17", P193_TAIL),
    ("195", "MAC_24", P195_TAIL),
]

def build_893a(src_mac, tail_hex):
    payload = b"\u0000" * 10 + bytes.fromhex(tail_hex)
    return Ether(dst=FF, src=src_mac, type=0x893a) / Raw(load=payload)

FRAMES = [(lbl, build_893a(src, tail)) for (lbl, src, tail) in BEACONS]

stop = {"run": True}
sent = {"193": 0, "195": 0}

def pump(seconds):
    interval = 2.0
    next_ = time.time()
    end = time.time() + seconds
    print("pump 89-3A for %ds, ~every %.1fs" % (seconds, interval))
    while stop["run"] and time.time() < end:
        for lbl, frame in FRAMES:
            try:
                sendp(frame, iface=IF_ETH4, loop=0, verbose=False)
                sent[lbl] += 1
                print("%s [893A] %s src=%s payload=%dB (sent=%d)" %
                      (time.strftime("%H:%M:%S"), lbl, frame[Ether].src, len(frame), sent[lbl]))
            except Exception as e:
                print("send err", str(e)[:60])
        next_ += interval
        while time.time() < next_ and stop["run"]:
            time.sleep(0.2)

# ---- Beryl polling ----
def beryl_state():
    try:
        G.login("root", os.environ.get("GLPW", "__GLPW__"))
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
        h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
        ws = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
        st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
        return ws.get("wpslist", []), st.get("onbd_scan_status"), st.get("node_add_status")
    except Exception as e:
        return ["RPC_ERR %s" % str(e)[:80]], None, None

def poller(seconds):
    print("polling Beryl wpslist/i1905d for %ds" % seconds)
    end = time.time() + seconds
    last = None
    while stop["run"] and time.time() < end:
        wl, scan, add = beryl_state()
        macs = sorted({(e.get("mac") if isinstance(e, dict) else e) for e in wl})
        line = "wpslist_macs=%s scan=%s add=%s" % (macs, scan, add)
        if line != last:
            print("%s %s" % (time.strftime("%H:%M:%S"), line))
            last = line
        time.sleep(6)

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 90
t1 = threading.Thread(target=pump, args=(secs,))
t2 = threading.Thread(target=poller, args=(secs,))
t1.start(); t2.start()
# wait for both (they self-stop at secs)
time.sleep(secs + 2)
stop["run"] = False
t1.join(timeout=5); t2.join(timeout=5)

# final state + i1905d RX check
wl, scan, add = beryl_state()
print("\n== FINAL Beryl wpslist ==")
print(json.dumps(wl, indent=1)[:600])
print("scan:", scan, "add:", add)
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, _ = b.run("grep -aiE 'RX|ac:8f:a9|e0:1f:2b' /var/log/i1905d.log | tail -12; echo '--- RX count:'; grep -aci 'RX' /var/log/i1905d.log", timeout=30)
print(out if out.strip() else "(no RX/193/195 lines in i1905d log)")
b.close()
print("DONE - 193 sent=%d, 195 sent=%d" % (sent["193"], sent["195"]))


