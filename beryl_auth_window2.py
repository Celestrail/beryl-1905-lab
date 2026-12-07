"""Corrected AGEN_AUTH window experiment:
 [A] restart gl-mesh (fresh scan + fresh code) with new_join_confirmed re-asserted
 [B] probe WPS-init RPC names; call whichever exists
 [C] fire 193+195 AGEN_AUTH SEARCH frames over the 120s scan window (~9 rounds)
 [D] sniff + PROPER decode of controller 0x0004 VENDOR TLVs (u16 type=0x000b locate -> OUI+I4+gl_ie attrs)
 [E] verdict: 'pending auth' / 'PRECONFIG' / 'blocked' / 'vendor specific msg 3' / wpslist / mesh_node
 STOP on any auth-fail reaction (AGENT_AUTH_FAIL_MAX=5 budget)."""
import os, sys, json, hashlib, time, threading, struct
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, Raw, sendp, sniff

b = BerylSSH()
def bsh(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

def rpc(m,p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch=G.rpc("challenge",{"username":"root"})["result"]; cr=G.sha256_crypt(os.environ.get("GLPW","__GLPW__"),ch["salt"])
    sid=G.rpc("login",{"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r=G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])); return r.get("result",r.get("error"))

print("== [A] fresh restart ==")
print(bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci set gl-mesh.@base[0].onboard=1; uci commit gl-mesh; "
          "/etc/init.d/gl-mesh restart; sleep 6; /etc/init.d/gl-mesh status 2>/dev/null | head -4", t=60))
time.sleep(6)
live = rpc("get_onbd_code",{}).get("onbd_code",{})
CODE, REMAIN = live.get("code",""), live.get("remain",0)
print("fresh code=%s remain=%s" % (CODE, REMAIN))

print("== [B] WPS-init RPC probe ==")
for m in ("init_wps","start_wps","wps_pbc","initiate_wps","start_wps_pbc","init_wps_pbc","set_wps","wps_init"):
    print("  %-16s -> %s" % (m, json.dumps(rpc(m, {}))[:100]))

print("== [C] build both AGEN_AUTH frames (fresh code, same salt) ==")
BUILD = r"""
local onbd=require 'gl.mesh.onbd'
local i1905=require 'gl.mesh.i1905'
local utils=require 'gl.mesh.utils'
local OUI=utils.get_gl_mesh_oui()
local function hx(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE=%s
local SALT='0123456789abcdef'
local function fire(tag, mac, fmac)
  local proof=onbd.calc_proof(CODE, fmac, SALT)
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
             .. string.char(onbd.DATA_TYPE_SALT) .. SALT
             .. string.char(onbd.DATA_TYPE_PROOF) .. proof
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
  local okv,vie,vr=pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
  if not okv then print(tag..' VIEFAIL '..tostring(vr)) return end
  local content = OUI .. string.pack('>I4', onbd.OUI_TYPE_AGEN_AUTH) .. vie
  local c=i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x8100)
  c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fmac) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
  local okp,pkt=pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then print(tag..' '..hx(pkt)) end
end
fire('A193','MAC_17','ac8fa9fa8261')
fire('A195','MAC_24','e01f2bd1b381')
print('BUILT code='..CODE)
"""
rc,out,err=b.run("cat > /tmp/_a2.lua <<'AEOF'\n%s\nAEOF\n/usr/bin/eco /tmp/_a2.lua 2>&1; rm -f /tmp/_a2.lua"%(BUILD.replace("%s",json.dumps(CODE),1)),timeout=60)
lines={}
for ln in out.splitlines():
    p=ln.split(' ',1)
    if p[0] in ('A193','A195'): lines[p[0]]=p[1].strip()
fr193=Ether(dst="MAC_03",src="MAC_17",type=0x893a)/Raw(load=bytes.fromhex(lines['A193']))
fr195=Ether(dst="MAC_03",src="MAC_24",type=0x893a)/Raw(load=bytes.fromhex(lines['A195']))
print("frames staged: 193 L2=%dB, 195 L2=%dB" % (len(bytes(fr193)), len(bytes(fr195))))

IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
before=int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
        cap.append(bytes(p))
sniffer=threading.Thread(target=lambda: sniff(iface=IF,timeout=125,filter="ether proto 0x893a",prn=cb,store=0),daemon=True)
sniffer.start()
print("trigger ->", json.dumps(rpc("trigger_onbd_scan",{}))[:80])
t0=time.time(); rounds=0
while time.time()-t0 < 118:
    sendp(fr193,iface=IF,loop=0,verbose=False); sendp(fr195,iface=IF,loop=0,verbose=False)
    rounds+=1
    if rounds==4:
        print("mid-window log check:", bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'pending auth|blocked|PRECONFIG|auth fail' | head -5" % (before+1), t=30))
    time.sleep(12)
print("fired %d rounds" % rounds)
time.sleep(14); sniffer.join(timeout=6)

print("== [D] proper decode of controller 0x0004 vendor TLVs ==")
def find_vendor_tlv(raw):
    """find u16 type=0x000b u16 len then value=OUI(3)+I4(4)+gl_ie; return (gltype, gl_ie bytes)"""
    # locate b'\\x0b\\x00' followed by OUI 9483c4 a few bytes later
    i=0
    while True:
        i=raw.find(b'\x0b\x00', i)
        if i<0: return None
        ln=struct.unpack('>H',raw[i+2:i+4])[0]
        val=raw[i+4:i+4+ln]
        if val[:3]==bytes.fromhex('9483c4') and len(val)>=7:
            glt=struct.unpack('>I',val[3:7])[0]
            gl_ie=val[7:7+ln-7]
            return glt, gl_ie
        i+=2
decoded=set()
for raw in cap:
    d=find_vendor_tlv(raw)
    if d is None: continue
    glt, gl_ie = d
    if glt in (1,2,3):  # CNTR_PUBKEY / CNTR_BH / AGEN_AUTH
        decoded.add(('SPECIAL', glt, gl_ie[:48].hex()))
print("controller SPECIAL gl_type dispatches:", [x for x in decoded] or "(none of 1/2/3 seen)")
# also sample generic: dump attrs walk of first 300B
for raw in cap[:300]:
    d=find_vendor_tlv(raw)
    if d:
        glt, gl_ie = d
        print("sample gl_ie len=%d head=%s" % (len(gl_ie), gl_ie[:40].hex()))
        break

print("== [E] VERDICT ==")
out=bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'pending auth|PRECONFIG|blocked|candidat|adding agent|add node|shared_key|scan (started|finished)|vendor specific msg|auth' | head -25" % (before+1), t=40)
print(out if out.strip() else "(no verdict lines)")
print("wpslist:", json.dumps([(e.get("mac"),e.get("status"),e.get("last_status")) for e in rpc("get_wps_status",{}).get("wpslist",[])]))
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node").strip())
print("code:", json.dumps(rpc("get_onbd_code",{})))
b.close()
print("EXPERIMENT DONE")


