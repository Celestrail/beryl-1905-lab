"""Does Beryl RESPOND to the join? (a) grep all recent i1905d logs for Beryl-TX 0x0008/0x0009 (AP-autoconfig RESPONSE/WSC).
(b) send a richer AP_AUTOCONFIGURATION_SEARCH from both beacons (with SEARCHED_ROLE + FREQ_BAND TLVs), then
    capture Beryl's response + wpslist/node_add. This is the 'back and forth' we relay."""
import os, sys, time, json, random, hashlib, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sendp
import gl_router as G
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=50):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A] any Beryl-TX AP-autoconfig RESPONSE(0x0008)/WSC(0x0009) already? ==")
print(bsh("grep -ah 'type: 0x000[89]' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -12") )

# ---- richer SEARCH: Beryl's valid frame, type->0x0007, plus searched-role + freq-band TLVs ----
d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
MCAST = bytes.fromhex("0180c2000013")

# GL.iNet i1905 TLV (from i1905.lua): SEARCHED_ROLE=4 (u16), AUTOCONFIG_FREQ_BAND=5 (u16), END_OF_MESSAGE=0
def tlv_u16(t, v):
    return t.to_bytes(1,"big") + (2).to_bytes(1,"big") + v.to_bytes(2,"big")
# searched role: AP_AGENT (=1 in i1905.1 AP-autoconfig role enum); band: auto(0)
EXTRA = tlv_u16(4, 0x0001) + tlv_u16(5, 0x0000) + tlv_u16(0, 0)  # + END_OF_MESSAGE

def search_frame(mac, mcast=True):
    macb = bytes.fromhex(mac.replace(":",""))
    # take only Beryl's header (24 bytes L2+i1905 hdr), rebuild a clean i1905 body = EXTRA TLVs
    f = bytearray()
    f += (MCAST if mcast else macb)          # dst
    f += macb                                 # src
    f += (0x893a).to_bytes(2,"big")          # etype
    f += b"\x00\x00"                         # i1905 'xx' prefix
    f += (0x0007).to_bytes(2,"big")          # type AP_AUTOCONFIGURATION_SEARCH
    f += random.randint(0,65535).to_bytes(2,"big")  # mid
    f += (0).to_bytes(1,"big")               # fid
    f += (0xC0).to_bytes(1,"big")            # flag: last_fragment
    f += EXTRA                               # TLVs
    return bytes(f)

BEACONS = [("193","MAC_17"), ("195","MAC_24")]
sent = {}
def pump():
    for i in range(10):
        for lbl,mac in BEACONS:
            try:
                sendp(search_frame(mac), iface=IF, loop=0, verbose=False)
                sent[lbl]=sent.get(lbl,0)+1
            except Exception as e:
                print("send err",str(e)[:50])
        time.sleep(3)

def beryl_status():
    try:
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge", {"username":"root"})["result"]
        cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
            ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
        st = G.rpc("call",[sid,"mesh","get_status",{}]).get("result",{}).get("status",{})
        ws = G.rpc("call",[sid,"mesh","get_wps_status",{}]).get("result",{})
        return st, ws.get("wpslist",[])
    except Exception as e:
        return {"err":str(e)[:60]}, []

t = threading.Thread(target=pump, daemon=True); t.start()
time.sleep(35)
print("\n== [B] Beryl response to enriched SEARCH ==")
print(bsh("grep -ah 'type: 0x000[89]' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -14") )
print("-- last 6 i1905d lines --")
print(bsh("tail -6 /var/log/i1905d.log"))
st, wl = beryl_status()
print("\n== [C] state after enriched SEARCH ==")
print("node_add:", st.get("node_add_status"), "| onbd_scan:", st.get("onbd_scan_status"))
print("wpslist:", json.dumps(wl)[:300])
print("sent:", sent)
b.close()
print("DONE")


