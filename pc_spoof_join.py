"""Spoof a Nokia i1905.1 AP-autoconfig JOIN from both beacons (193 + 195 MACs) toward Beryl,
then relay/capture Beryl's responses.  Uses Beryl's OWN captured i1905 frame as the byte template
(valid header + TLVs Beryl accepts) and flips the GL.iNet CMDU msg_type to AP_AUTOCONFIGURATION_SEARCH.

GL.iNet i1905 msg_type numbering (from i1905.lua):
  0 TOPOLOGY_DISCOVERY, 1 NOTIFICATION, 2 QUERY, 3 RESPONSE, 4 VENDOR_SPECIFIC,
  5 LINK_METRIC_QUERY, 6 LINK_METRIC_RESPONSE, 7 AP_AUTOCONFIGURATION_SEARCH,
  8 AP_AUTOCONFIGURATION_RESPONSE, 9 AP_AUTOCONFIGURATION_WSC, 10 AP_AUTOCONFIGURATION_RENEW

i1905 frame layout (GL.iNet, from i1905.lua cmdu_from '>xxHHBB' after L2):
  [L2 dst 6][L2 src 6][etype 2 =0x893a][xx 2 (prefix=00 00)][type H][mid H][fid B][flag B][TLVs...]
so msg_type bytes = frame[16:18].
"""
import os, sys, json, time, random, threading, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sendp
import gl_router as G
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])          # Beryl's 387B i1905 frame (valid TLVs)
assert int.from_bytes(TEMPLATE[12:14],"big")==0x893A
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("iface:", IF, "| template len:", len(TEMPLATE), "| tmpl type bytes:", TEMPLATE[16:18].hex())

MCAST = bytes.fromhex("0180c2000013")   # MAC_03 (i1905 AL multicast)
SEARCH  = 0x0007   # AP_AUTOCONFIGURATION_SEARCH  (GL.iNet numbering)
TYPES   = {"SEARCH":SEARCH}

BEACONS = [("193","MAC_17"), ("195","MAC_24")]

def make_frame(mac, mtype, new_mid=True):
    macb = bytes.fromhex(mac.replace(":",""))
    f = bytearray(TEMPLATE)
    f[0:6]  = MCAST
    f[6:12] = macb
    f[12:14] = (0x893a).to_bytes(2,"big")
    f[16:18] = mtype.to_bytes(2,"big")
    if new_mid:
        f[18:20] = random.randint(0,65535).to_bytes(2,"big")
    return bytes(f)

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

stop={"run":True}
sent={"193":0,"195":0}
def pump(secs):
    end=time.time()+secs
    while stop["run"] and time.time()<end:
        for lbl,mac in BEACONS:
            try:
                sendp(make_frame(mac,SEARCH), iface=IF, loop=0, verbose=False)
                sent[lbl]+=1
            except Exception as e:
                print("send err",str(e)[:50])
        time.sleep(3)

def watcher(secs):
    end=time.time()+secs
    last=None
    while stop["run"] and time.time()<end:
        time.sleep(8)
        st,wl = beryl_status()
        macs = sorted({(e.get("mac") if isinstance(e,dict) else e) for e in wl})
        line="node_add=%s onbd_scan=%s wpslist=%s"%(st.get("node_add_status"),st.get("onbd_scan_status"),macs)
        if line!=last:
            print("%s BERYL %s"%(time.strftime("%H:%M:%S"),line)); last=line
    # final RX capture from Beryl
    b=BerylSSH()
    rc,out,_=b.run("grep -aE 'ac:8f:a9|e0:1f:2b|AP_AUTOCONFIG|0x0007|0x0008|0x0009' /var/log/i1905d.log | tail -25",timeout=30)
    print("\n==== Beryl i1905d RX / AP-autoconfig lines ====")
    print(out if out.strip() else "(no AP-autoconfig lines yet)")
    rc,out,_=b.run("tail -12 /var/log/i1905d.log",timeout=30)
    print("---- last i1905d lines ----"); print(out)
    b.close()

secs=int(sys.argv[1]) if len(sys.argv)>1 else 60
t1=threading.Thread(target=pump,args=(secs,)); t1.start()
t2=threading.Thread(target=watcher,args=(secs,)); t2.start()
time.sleep(secs+2); stop["run"]=False
t1.join(timeout=5); t2.join(timeout=5)
st,wl=beryl_status()
print("\n== FINAL ==")
print("sent:",sent)
print("node_add_status:",st.get("node_add_status"),"| onbd_scan:",st.get("onbd_scan_status"))
print("wpslist:",json.dumps(wl)[:400])
print("DONE")


