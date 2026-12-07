"""Fire the OUI_TYPE_AGEN_AUTH proof frames (code-pairing path) - ONE controlled burst.
 - fresh live code via RPC, rebuild frames ON-BOX (same salt as staged)
 - burst 193 SEARCH only (3 rounds), watch gl-mesh log for 'pending auth' vs 'auth fail'
 - STOP after burst 1; only if pending-auth success, do 195 + add_nodes commit in a follow-up"""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, Raw, sendp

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
if not CODE or int(REMAIN or 0) <= 30:
    print("code dead/short - retrigger via refresh path first"); raise SystemExit

# rebuild frames on-box with the fresh code (SEARCH only, agent-scan VIE still needed too)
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
local c=i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x7F00)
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
print("frame L2=%dB head=%s" % (len(bytes(fr)), hx[:40]))

IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
before=int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
# burst: 3 rounds, interleaved with a scan trigger
sendp(fr, iface=IF, loop=0, verbose=False); time.sleep(1)
sendp(fr, iface=IF, loop=0, verbose=False)
print("trigger ->", json.dumps(rpc("trigger_onbd_scan",{}))[:80])
time.sleep(2.5); sendp(fr, iface=IF, loop=0, verbose=False)
time.sleep(8)
out=bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'pending auth|auth|PRECONFIG|candidat|add node|shared_key|agen|blocked|scan finished|invalid' | head -20" % (before+1), t=40)
print("== gl-mesh reactions ==")
print(out if out.strip() else "(no reaction lines yet)")
print("i1905d RX:", bsh("grep -ah 'RX src: ac:8f' /var/log/i1905d.log | tail -3", t=30))
ws=rpc("get_wps_status",{})
print("wpslist:", json.dumps([(e.get("mac"),e.get("status"),e.get("last_status")) for e in ws.get("wpslist",[])]))
print("code now:", json.dumps(rpc("get_onbd_code",{})))
b.close()
print("BURST-1 DONE - read the verdict before deciding on 195/add_nodes")


