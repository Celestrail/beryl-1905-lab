"""Full-window AGEN_AUTH pairing attempt for 193, with complete scan-window verdict.
 - trigger scan (120s window), fire 193's proof frame ~every 10s during it (12 rounds)
 - watch i1905d RX + gl-mesh for: 'set pending auth', 'PRECONFIG-CANDIDATE', 'adding agent',
   'add nodes', 'auth fail'/invalid, 'scan finished: <verdict>'
 - post-window: wpslist, get_status node_add, get_onbd_code, /proc mesh_node
 - ALSO: capture controller 0x0004 frames during the window to see if OUI_TYPE_AGEN_AUTH(3)
   or SALT now appears in its broadcasts (it may publish salt for the proof path)"""
import os, sys, json, hashlib, time, threading, struct
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, Raw, sendp, sniff

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

def rpc(m,p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch=G.rpc("challenge",{"username":"root"})["result"]; cr=G.sha256_crypt(os.environ.get("GLPW","__GLPW__"),ch["salt"])
    sid=G.rpc("login",{"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r=G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])); return r.get("result",r.get("error"))

live = rpc("get_onbd_code",{}).get("onbd_code",{})
CODE, REMAIN = live.get("code",""), live.get("remain",0)
print("live code=%s remain=%s" % (CODE, REMAIN))
if int(REMAIN or 0) <= 140:
    print("code window too short for a 120s scan - re-triggering code refresh")
    r = rpc("set_onboard_code", {"code": CODE})
    time.sleep(2)
    live = rpc("get_onbd_code",{}).get("onbd_code",{})
    CODE, REMAIN = live.get("code",""), live.get("remain",0)
    print("after refresh code=%s remain=%s" % (CODE, REMAIN))

BUILD = r"""
local onbd=require 'gl.mesh.onbd'
local i1905=require 'gl.mesh.i1905'
local utils=require 'gl.mesh.utils'
local OUI=utils.get_gl_mesh_oui()
local function hx(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE=%s
local SALT='0123456789abcdef'
local mac, fmac = 'MAC_17', 'ac8fa9fa8261'
local proof=onbd.calc_proof(CODE, fmac, SALT)
local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
           .. string.char(onbd.DATA_TYPE_SALT) .. SALT
           .. string.char(onbd.DATA_TYPE_PROOF) .. proof
           .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
local okv,vie,vr=pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
if not okv then print('VIEFAIL '..tostring(vr)) os.exit(1) end
local content = OUI .. string.pack('>I4', onbd.OUI_TYPE_AGEN_AUTH) .. vie
local c=i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x8000)
c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
pcall(function() c:set_relay_mcast(false) end)
pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fmac) end)
pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
local okp,pkt=pcall(function() return c:pack() end)
if not okp then print('PACKFAIL '..tostring(pkt)) os.exit(1) end
print('AUTH193 ' .. hx(pkt))
"""
rc,out,err=b.run("cat > /tmp/_a1.lua <<'AEOF'\n%s\nAEOF\n/usr/bin/eco /tmp/_a1.lua 2>&1; rm -f /tmp/_a1.lua"%(BUILD.replace("%s",json.dumps(CODE),1)),timeout=60)
hx=None
for ln in out.splitlines():
    p=ln.split(' ',1)
    if p[0]=='AUTH193': hx=p[1].strip()
if not hx or len(hx)<200:
    print("frame build failed:", out[:300], err[:200]); b.close(); raise SystemExit
fr = Ether(dst="MAC_03", src="MAC_17", type=0x893a)/Raw(load=bytes.fromhex(hx))
print("frame L2=%dB" % len(bytes(fr)))

IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
before=int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
# capture controller frames during window for salt/pubkey check
cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
        cap.append(bytes(p))
sniffer=threading.Thread(target=lambda: sniff(iface=IF,timeout=130,filter="ether proto 0x893a",prn=cb,store=0),daemon=True)
sniffer.start()

print("trigger ->", json.dumps(rpc("trigger_onbd_scan",{}))[:80])
t0=time.time()
rounds=0
while time.time()-t0 < 115:
    try: sendp(fr, iface=IF, loop=0, verbose=False)
    except Exception: pass
    rounds+=1
    time.sleep(9.5)
print("fired %d rounds over ~%ds" % (rounds, time.time()-t0))
time.sleep(15)  # let scan window close (120s) + scan-finished verdict log
sniffer.join(timeout=5)

out=bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'pending auth|PRECONFIG|candidat|adding agent|add node|shared_key|blocked|scan finished|invalid|vendor specific msg|auth' | head -25" % (before+1), t=40)
print("== gl-mesh verdict lines ==")
print(out if out.strip() else "(none)")
print("== i1905d RX count (193 SEARCH) ==")
print(bsh("grep -ac 'RX src: ac:8f' /var/log/i1905d.log", t=30))
print("== controller frames: OUI_TYPE dispatches seen ==")
seen=set()
for raw in cap:
    i=raw.find(bytes.fromhex("9483c4"))
    if i<0: continue
    g=raw[i:]
    if len(g)>=8: seen.add(struct.unpack('>I',g[3:7])[0])
print("  I4 values:", sorted(seen))
ws=rpc("get_wps_status",{})
print("wpslist:", json.dumps([(e.get("mac"),e.get("status"),e.get("last_status")) for e in ws.get("wpslist",[])]))
st=rpc("get_status",{})
print("status:", json.dumps(st)[:300])
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node").strip())
print("code now:", json.dumps(rpc("get_onbd_code",{})))
b.close()
print("WINDOW DONE")


