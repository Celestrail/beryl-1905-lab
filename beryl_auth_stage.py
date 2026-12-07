"""Code/proof pairing (OUI_TYPE_AGEN_AUTH) - learn controller salt + stage the agent-auth VIEs.
 [1] sniff controller 0x0004 (VENDOR_SPECIFIC) broadcasts -> decode gl_ie: find OUI_TYPE_AGEN_AUTH(3) + SALT attr
 [2] calc_proof determinism + byte-length check (live code, hex fmac, 16B salt)
 [3] build OUI_TYPE_AGEN_AUTH VIEs for BOTH beacons (live code + controller salt) -> hex, staged NOT fired
 [4] gl-mesh log: any 'pending_auth' / 'PRECONFIG' / 'code' lines since last boot (is the code path even logging)
 -> next pass fires [3] during a triggered scan."""
import os, sys, json, hashlib, struct
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, sniff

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
print("live onbd_code=%s remain=%s" % (CODE, REMAIN))

print("== [1] sniff controller 0x0004 gl_ie (find AGEN_AUTH + SALT) ==")
BERYL={"MAC_09","MAC_08"}; cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in BERYL:
        cap.append(bytes(p))
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
sniff(iface=IF,timeout=14,filter="ether proto 0x893a",prn=cb,store=0)
print("captured %d Beryl i1905 frames" % len(cap))
shapes={}
for raw in cap:
    i=raw.find(bytes.fromhex("9483c4"))
    if i<0: continue
    g=raw[i:]                      # OUI(3)+I4(glttype)+dd+I4(len)+type+attrs
    if len(g)<13: continue
    glt=struct.unpack('>I',g[3:7])[0]
    dd=g[7]; i4len=struct.unpack('>I',g[8:12])[0]
    gltype=g[12]
    attrs=g[13:13+max(0,i4len-3-1)] if i4len>4 else b''
    shapes.setdefault((glt,gltype), []).append(attrs)
print("distinct (gl_type, attr-type) shapes: %s" % sorted(set((a,b) for (a,b) in shapes)))
for (glt,gltype), al in shapes.items():
    for attrs in al[:2]:
        print("  glt=%d type=%d attrs=%s" % (glt, gltype, attrs.hex()[:96]))
# is a SALT present in any controller broadcast?
salt_hex=None; auth_attrs=None
for (glt,gltype), al in shapes.items():
    for attrs in al:
        # attrs = seq of (type,1B-payload); look for type 2 (SALT)
        j=0
        while j+1 < len(attrs):
            t=attrs[j]; j+=1
            ln = attrs[j]; j+=1
            payload=attrs[j:j+ln]; j+=ln
            if t==2:
                salt_hex=payload.hex(); print("  >> controller SALT in glt=%d: %s (len %d)" % (glt, salt_hex, len(payload)))
        if glt==3 or gltype==3: auth_attrs=attrs
print("controller AGEN_AUTH attrs:", auth_attrs.hex() if auth_attrs else "(none - no type-3 broadcast seen)")

print("== [2] calc_proof determinism ==")
DET=r"""
local onbd=require 'gl.mesh.onbd'
local function hx(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE=%s
local salt='0123456789abcdef'
local p1=onbd.calc_proof(CODE,'ac8fa9fa8261',salt)
local p2=onbd.calc_proof(CODE,'ac8fa9fa8261',salt)
print('calc_proof type='..type(p1)..' len='..#(p1 or '')..' det='..tostring(p1==p2))
if type(p1)=='string' then print('proof32='..hx(p1)) end
-- does calc_proof use CODE as string vs as bytes? also try numeric
local p3=pcall(function() return onbd.calc_proof(tonumber(CODE),'ac8fa9fa8261',salt) end)
print('calc_proof(numeric-code) ok='..tostring(p3))
print('DET_DONE')
"""
rc,out,err=b.run("cat > /tmp/_d.lua <<'DEOF'\n%s\nDEOF\n/usr/bin/eco /tmp/_d.lua 2>&1; rm -f /tmp/_d.lua"%(DET.replace("%s", json.dumps(CODE))),timeout=50)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:200])

print("== [3] build AGEN_AUTH VIEs for both beacons (controller salt if found) ==")
SALT = salt_hex if salt_hex else "0123456789abcdef"
BUILD = r"""
local onbd=require 'gl.mesh.onbd'
local i1905=require 'gl.mesh.i1905'
local utils=require 'gl.mesh.utils'
local OUI=utils.get_gl_mesh_oui()
local function hx(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE=%s
local SALT=%s
local function fire(tag, mac, fmac)
  local proof=onbd.calc_proof(CODE, fmac, SALT)
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
             .. string.char(onbd.DATA_TYPE_SALT) .. SALT
             .. string.char(onbd.DATA_TYPE_PROOF) .. proof
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
  local okv,vie,vr=pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
  if not okv then print(tag..' VIEFAIL '..tostring(vr)) return end
  local content = OUI .. string.pack('>I4', onbd.OUI_TYPE_AGEN_AUTH) .. vie
  -- carry it in BOTH plausible CMDUs: SEARCH(7) + PUSH_BUTTON_JOIN_NOTIFICATION(12)
  for _,cmduname in pairs({'AP_AUTOCONFIGURATION_SEARCH','PUSH_BUTTON_JOIN_NOTIFICATION'}) do
    local ct = i1905['CMDU_TYPE_'..cmduname] or i1905[cmduname]
    local c=i1905.cmdu_new(ct, 0x7E00)
    c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
    pcall(function() c:set_relay_mcast(false) end)
    pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fmac) end)
    pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
    local okp,pkt=pcall(function() return c:pack() end)
    if okp and type(pkt)=='string' then print(tag..' ['..cmduname..' ct='..ct..'] L2len='..#pkt..' FRAME='..hx(pkt))
      else print(tag..' ['..cmduname..'] PACKFAIL '..tostring(pkt)) end
    pcall(function() io.open('/tmp/_auth_'..tag..'_'..cmduname..'.hex','w'):write(hx(pkt)) end)
  end
end
fire('A193','MAC_17','ac8fa9fa8261')
fire('A195','MAC_24','e01f2bd1b381')
print('STAGE_DONE code='..CODE..' salt='..SALT)
"""
rc,out,err=b.run("cat > /tmp/_b.lua <<'BEOF'\n%s\nBEOF\n/usr/bin/eco /tmp/_b.lua 2>&1; rm -f /tmp/_b.lua"%(BUILD.replace("%s",json.dumps(CODE),1).replace("%s",json.dumps(SALT),1)),timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:200])

print("== [4] gl-mesh: pending_auth / PRECONFIG / code lines ==")
print(bsh("grep -aE 'pending_auth|PRECONFIG|code|AUTH|agen_auth|AGEN_AUTH' /var/log/gl-mesh 2>/dev/null | grep -aviE 'AMX|amx' | tail -15", t=40))
b.close()
print("DONE")


