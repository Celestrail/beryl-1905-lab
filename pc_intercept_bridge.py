"""PASSIVE INTERCEPTOR - bridge era. Sniff the 193-side (Ethernet4, now 8.227 /
ICS shared) + Beryl-side (Wi-Fi2 8.212) + the ICS 137.x virtual, log:
  0x893a   Nokia wired beacon-detect
  i1905d/WSC multicast  MAC_03 / :0b
  mDNS nokiadevice.local
  + 20s raw-etype heartbeat so a dead sniffer is obvious.
No spoof, no forward - pure interception of how 193 <-> Beryl really comm."""
import os, sys, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""):
    os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
from scapy.all import conf, sniff, Ether, IP, UDP

LOG = open(os.path.join(os.getcwd(),"pc_bridge.log"),"a",buffering=1)
def log(tag,msg):
    line = "%s %s | %s" % (time.strftime("%H:%M:%S"),tag,msg)
    print(line, flush=True); LOG.write(line+"\n")

I1905="MAC_03"; WPS="MAC_01"
MCAST=(I1905,WPS,"MAC_02")
stats={}
def _st(t,k,n=1):
    s=stats.setdefault(t,{}); s[k]=s.get(k,0)+n

def interest(tag,pkt):
    raw=bytes(pkt); et=pkt[Ether].type
    sm=pkt[Ether].src.lower(); dm=pkt[Ether].dst.lower()
    if et==0x893a:
        _st(tag,"893a"); log("893A","%s src=%s len=%d tail=%s"%(tag,sm,len(raw),raw[24:90].hex())); return
    if dm in MCAST or sm in MCAST:
        t="WSC" if (dm==WPS or sm==WPS) else "i1905d"
        _st(tag,t); log(t,"%s src=%s dst=%s len=%d head=%s"%(tag,sm,dm,len(raw),raw[14:60].hex())); return
    if pkt.haslayer(UDP) and (pkt[UDP].dport==5353 or pkt[UDP].sport==5353):
        p=bytes(pkt[UDP].payload)
        if b"nokiadevice" in p:
            _st(tag,"mdns"); log("MDNS","%s src=%s nokiadevice len=%d"%(tag,sm,len(p))); return
    # ARP learning (137.x / 8.x devices)
    if pkt.haslayer(IP):
        pass

def run_if(key,tag):
    while True:
        try:
            sniff(iface=key,timeout=30,prn=lambda p: interest(tag,p),store=0,
                  lfilter=lambda p: Ether in p)
        except Exception as e:
            log(tag,"sniff err %s re-arm"%str(e)[:40]); time.sleep(3)

# NICs to watch, tagged by role - match by GUID/MAC (scapy IP attr is unreliable)
GUID_ICS=  "43B73359"   # 192.168.137.1 ICS virtual (where 193 lands)
GUID_ETH4= "3B1A51C4"   # Ethernet 4, ICS shared/193-side (8.227)
GUID_WF2=  "65EF14C5"   # Wi-Fi 2, Beryl uplink (8.212)
def _match(k,want):
    return want in k.upper()
watch=[]
for k in list(conf.ifaces.keys()):
    low=k.lower()
    if "loopback" in low or "bluetooth" in low: continue
    if _match(k,GUID_ICS):
        watch.append((k,"ics137")); log("MAIN","armed ics137 on %s"%k)
    elif _match(k,GUID_ETH4):
        watch.append((k,"193side_eth4")); log("MAIN","armed 193side_eth4 on %s"%k)
    elif _match(k,GUID_WF2):
        watch.append((k,"berylside_wifi")); log("MAIN","armed berylside_wifi on %s"%k)

def hb():
    while True:
        time.sleep(20)
        log("HB","%s"%(" ".join("%s=%s"%(t,stats.get(t,{})) for t in
            ["193side_eth4","berylside_wifi","ics137"] if stats.get(t))))

for k,tag in watch:
    threading.Thread(target=run_if,args=(k,tag),daemon=True).start()
threading.Thread(target=hb,daemon=True).start()
secs=int(sys.argv[1]) if len(sys.argv)>1 else 480
log("MAIN","INTERCEPTOR running %ds on %d NICs [%s] - PLUG IN 193 + TRIGGER"%
    (secs,len(watch),",".join(t for _,t in watch)))
time.sleep(secs)
for t in ["193side_eth4","berylside_wifi","ics137"]:
    log("MAIN","FINAL %s=%s"%(t,stats.get(t,{})))
log("MAIN","DONE")

