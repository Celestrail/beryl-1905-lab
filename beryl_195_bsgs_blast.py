"""Fire the BSGS PC-beacon blast (193-success recipe, ported to 195/PC01) so 195's zerotouch
table flips ALCLB2PC0001 from 'pending(201)' to 'Detected' -> 195 completes zerotouch, exits
OOB-ROOT, i1905d emits 0x0007 AP_AUTOCONFIGURATION_SEARCH -> Beryl's OPEN GL gate adopts it.

Blast: 77-byte i1905 frame (EtherType 0x893a -> dst MAC_03 i1905 mcast),
root-claim serial = ALCLB2PC0001 (root region, byte[24:36]),
PC-table entry 'detected' bit (byte[50]=0x01), backhaul MAC = Wi-Fi2 (MAC_22).
Sent 2/s for 120s from the PC's Beryl-br-lan uplink Wi-Fi iface onto br-lan.

CONCURRENT: L1 session to 18.1 keeps re-firing gmode=start + polling (detected->Connected),
and Beryl side watches i1905d 0x0007 RX + gl-mesh adopt + topology, crash-guarded (re-block on move).
Reversible: blast is raw multicast i1905; stop blast = stop thread; 195 stays OOB/ROOT until
detected; Beryl overlays untouched."""
import os, sys, time, json, threading, datetime
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
_np = r"C:\Program Files\Npcap\W64"
if os.path.isdir(_np) and _np not in os.environ.get("PATH",""):
    os.environ["PATH"] = _np + ";" + os.environ["PATH"]
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
import requests, urllib3, socket
urllib3.disable_warnings()

from scapy.all import conf, sendp, Ether, Raw
import warnings; warnings.filterwarnings("ignore")

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
HOST = "192.168.18.1"; BASE = "https://" + HOST
WIFI2 = "MAC_22"      # PC Wi-Fi 2 MAC (Beryl br-lan uplink)
PC01  = b"ALCLB2PC0001"
M195  = "MAC_24"

# 77-byte BSGS i1905 frame: root-claim PC01, PC entry detected, backhaul Wi-Fi2
base = bytearray(bytes.fromhex(
    "00000004551900c00b0036e030050100"
    "304418a98601030c414c434c4232423238323832"
    "010c414c434c4232413535393334"
    "000c414c434c4232504330303031"
    "00010006b28fa9fa8261000000"))
# patch: root-claim=PC01, PC entry detected=0x01, backhaul=WIFI2
assert len(base) == 77
base[24:36] = PC01
base[50] = 0x01
base[68:74] = bytes.fromhex("bcfd0c4f241e")
FRAME = bytes(base)

names = list(conf.ifaces.keys())
pick = next((g for g in names if str(getattr(conf.ifaces[g],"ip","")).startswith("192.168.8.2")), None)
if not pick:
    print("NO Beryl-br-lan uplink iface found - abort (Wi-Fi2 on 192.168.8.2xx?). Ifaces:", names); sys.exit(1)
print("blast iface: %s (%s)" % (pick, conf.ifaces[pick].description))

stop = [time.time() + 120]
n = [0]
def blast():
    while time.time() < stop[0]:
        sendp(Ether(dst="MAC_03", src=WIFI2, type=0x893a)/Raw(load=FRAME), iface=pick, verbose=0)
        n[0]+=1; time.sleep(0.5)
bt = threading.Thread(target=blast, daemon=True); bt.start()
print("BLAST started @2/s 120s (PC01 detected, backhaul %s)" % WIFI2)

# L1 + re-fire start + poll
def q(c,t=40):
    b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
s = requests.Session(); s.verify=False
s.headers.update({"User-Agent":"Dalvik/2.1.0 (Android 16)","Accept-Charset":"UTF-8","Content-Type":"application/x-www-form-urlencoded"})
s.get(BASE+"/login_app.cgi?chk", timeout=10)
r = s.post(BASE+"/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
sc = r.headers.get("Set-Cookie","")
pairs=[p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
s.headers["Cookie"]="; ".join(p for p in pairs if not p.startswith("err="))
print("L1 18.1: cookie=%s" % s.headers.get("Cookie","")[:40])
# re-arm the PC01 beacon entry (195 rebooted on last gmode=start, table may be stale)
try:
    s.get(BASE+"/whw_onboarding_app.cgi", params={"act":"ConfigOnBoardFlag","onboardNew":"0"}, timeout=10)
    t1 = s.post(BASE+"/whw_zerotouchonb_app.cgi", data="act=AddBeacon&BeaconSrn=ALCLB2PC0001", timeout=12)
    print("re-arm AddBeacon PC01 ->", t1.status_code, t1.text[:100].replace("\n"," "))
    t2 = s.get(BASE+"/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=12)
    print("re-arm gmode=start ->", t2.status_code, t2.text[:120].replace("\n"," "))
except Exception as e:
    print("re-arm err:", str(e)[:60])
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
adopted=False; last=None
for i in range(15):
    time.sleep(8)
    # 195 zerotouch poll (re-fire start if still pending)
    try:
        t = s.get(BASE+"/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=8).text.split("\r\n\r\n",1)[-1]
        j=json.loads(t); bl=[(x.get("serialNo"),x.get("beaconStatus")) for x in (j.get("Beaconlist") or [{}])]
        ret=j.get("returnCode")
    except Exception: bl,ret=["?"],"?"
    if bl!=last: print(" t+%3ds 195 zt ret=%s beaconlist=%s" % (8*(i+1), ret, bl)); last=bl
    rx=q("grep -a 'RX src: e0:1f:2b' /var/log/i1905d.log | tail -1 | cut -c1-140")
    wsc=q("grep -ac '0x0009\\|0x000c' /var/log/i1905d.log")
    gl=q("tail -400 /var/log/gl-mesh | grep -aiE 'adding agent|PRECONFIG|got valid|on_pairing|SUCCESS|adopt' | tail -2")
    st=q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null|head -c 120").replace("\n"," ")
    topo="e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba=int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up=q("ubus list 2>/dev/null|grep -ac gl-mesh")=="1"
    if rx or gl or topo:
        print(" t+%3ds Beryl: up=%s crash=%d i195RX=%s | scan=[%s] wsc=%s topo=%s" % (8*(i+1), up, ba, (rx[:80] or "-"), st[:40], wsc, topo))
        if gl: print("       gl-mesh: "+gl.replace("\n"," | ")[:180])
    if ba>ba0 or not up:
        print(" !! crash -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        stop[0]=time.time()  # stop blast
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard failed; blast stopped; re-blocked")
    if topo: adopted=True; print(" >>> 195 IN GL TOPOLOGY!"); stop[0]=time.time(); break
stop[0]=time.time(); bt.join(timeout=3)
print("\n== final ==")
print("frames=%d | adopted=%s | i195 wsc_total=%s | Beryl crash=%s | scan=%s | topo=%s" % (
    n[0], adopted, q("grep -ac '0x0009\\|0x000c' /var/log/i1905d.log"),
    q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"),
    q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null|head -c 120").replace("\n"," "),
    q("ubus call gl-mesh get_topology 2>/dev/null|head -c 120").replace("\n"," ")))
try:
    ms=json.loads(s.get(BASE+"/mesh_status_web_app.cgi", timeout=8).text.split("\r\n\r\n",1)[-1])
    print("195 now: workMode=%s is_rgw=%s root=%s" % (ms.get("workMode"), json.dumps(ms.get("is_rgwSerialNo"))[:90], json.dumps(ms.get("root_info"))[:130]))
except Exception as e: print("195 re-read:", str(e)[:60])
print("DONE-BLAST")


