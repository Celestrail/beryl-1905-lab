"""v2: clone Beryl's OWN i1905 TOPOLOGY_DISCOVERY frame (etype 0x893a, valid CMDU header),
re-emit with L2 src = 193/195 MACs so i1905d learn_neighbor() registers them as AL peers.
Watch i1905d RX parse (type must read 0x0000/0x0004, not 0x3030) + wpslist + gl-mesh topo."""
import os, sys, json, time, threading, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH", ""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH", "")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sendp
import gl_router as G

# template = Beryl's own i1905 mcast frame (full 387-byte capture)
d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
tmpl = bytes.fromhex(d["i1905_mcast"][0][3])
assert int.from_bytes(tmpl[12:14], "big") == 0x893A, "template etype"
assert tmpl[0:6].hex(":") == "MAC_03", "template dst"
print("template: Beryl TOPOLOGY_DISCOVERY, len=%d, payload=%dB" % (len(tmpl), len(tmpl) - 14))

IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("iface:", IF)
I1905M = bytes.fromhex("0180c2000013")

def frame_for(mac_hex):
    mac = bytes.fromhex(mac_hex.replace(":", ""))
    out = bytearray(tmpl)
    out[0:6] = I1905M      # dst = i1905 AL multicast
    out[6:12] = mac        # src = the impersonated beacon
    return bytes(out)

def beryl_state():
    try:
        G.login("root", os.environ.get("GLPW", "__GLPW__"))
        ch = G.rpc("challenge", {"username": "root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
        h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
        ws = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
        st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
        return ws.get("wpslist", []), st
    except Exception as e:
        return ["ERR %s" % str(e)[:60]], {}

f193 = frame_for("MAC_17")
f195 = frame_for("MAC_24")
sent = {"193": 0, "195": 0}

def pump(secs):
    end = time.time() + secs
    while time.time() < end:
        for lbl, fr in (("193", f193), ("195", f195)):
            try:
                sendp(bytes(fr), iface=IF, loop=0, verbose=False, inter=0.1)
                sent[lbl] += 1
            except Exception as e:
                print("send err", str(e)[:60])
        time.sleep(2)

t = threading.Thread(target=pump, args=(90,), daemon=True)
t.start()
last = None
end = time.time() + 90
while time.time() < end:
    time.sleep(10)
    wl, st = beryl_state()
    macs = sorted({(e.get("mac") if isinstance(e, dict) else e) for e in wl})
    line = "wpslist=%s onbd_scan=%s node_add=%s topo_opt=%s" % (
        macs, st.get("onbd_scan_status"), st.get("node_add_status"),
        (st.get("topology_optimization") or {}).get("state"))
    if line != last:
        print("%s %s" % (time.strftime("%H:%M:%S"), line))
        last = line

print("\n== FINAL ==", sent)
wl, st = beryl_state()
print("wpslist:", json.dumps(wl)[:400])
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, _ = b.run("grep 'RX' /var/log/i1905d.log | tail -6; echo '--- nft known-al-macs:'; "
                   "nft list table inet i1905 2>/dev/null | head -20 || nft list tables 2>/dev/null | head", timeout=30)
print(out or "(empty)")
b.close()
print("DONE")


