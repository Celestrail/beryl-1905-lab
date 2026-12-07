"""Pin the correct calc_proof salt without firing (read-only / offline).
 [1] re-sniff ALL distinct controller I4 gl_types (find the onboarding/salt VIE, not just heartbeat 18)
 [2] introspect onbd_agent.agent_scan signature + what VIE it builds (the real joiner's salt source)
 [3] introspect onbd.parse_agent_scan_vie: which DATA_TYPEs it expects + order + salt handling
 [4] compute calc_proof with a battery of candidate salts (offline, no wire) -> table
"""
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
    r=G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])); return r.get("result", r.get("error"))

live = rpc("get_onbd_code",{}).get("onbd_code",{})
CODE, REMAIN = live.get("code",""), live.get("remain",0)
print("live code=%s remain=%s" % (CODE, REMAIN))

print("== [1] ALL distinct controller I4 gl_types + head ==")
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
        cap.append(bytes(p))
sniff(iface=IF,timeout=16,filter="ether proto 0x893a",prn=cb,store=0)
seen={}
for raw in cap:
    i=raw.find(bytes.fromhex("9483c4"))
    if i<0: continue
    g=raw[i:]
    if len(g)<8: continue
    glt=struct.unpack('>I',g[3:7])[0]
    body=g[7:7+48]
    seen.setdefault(glt, body.hex())
print("distinct gl_type values seen: %s" % sorted(seen))
for glt, hx in sorted(seen.items()):
    print("   gl_type=%d head48=%s" % (glt, hx))
# the onboarding VIE is likely gl_type 1 (CNTR_PUBKEY) or 3 (AGEN_AUTH) or a new one; 18=heartbeat
# dump the non-18 ones in full to /tmp for later
for glt, hx in sorted(seen.items()):
    if glt != 18:
        bsh("echo %s > /tmp/_vt%d.hex" % (hx, glt), t=15)

print("== [2]+[3] onbd_agent.agent_scan + parse_agent_scan_vie introspection ==")
INTRO = r"""
local onbd=require 'gl.mesh.onbd'
local ok_a, oa, ea = pcall(require, 'gl.mesh.onbd_agent')
local function hx(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end

print('-- agent_scan signature (pcall wrong args) --')
for _,a in ipairs({ {}, {'ac8fa9fa8261'}, {'ac8fa9fa8261','0871'}, {'ac8fa9fa8261','0871','salt'} }) do
  local ok,r,e = pcall(oa.agent_scan, table.unpack(a))
  local desc=table.concat(a,',')
  print(('  agent_scan{%s} -> ok=%s %s'):format(desc, tostring(ok), tostring(e):sub(1,80)))
end

print('-- parse_agent_scan_vie: call with a hand-built AGEN_AUTH vie to see what it reads --')
local code='%s'
local SALT1='0123456789abcdef'
local fmac='ac8fa9fa8261'
local proof=onbd.calc_proof(code, fmac, SALT1)
local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
           .. string.char(onbd.DATA_TYPE_SALT) .. SALT1
           .. string.char(onbd.DATA_TYPE_PROOF) .. proof
           .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
local okv,vie,ve=pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
print('build_vie AGEN_AUTH ok='..tostring(okv)..' len='..tostring(vie and #vie or 0))
if okv then
  local okp, parsed, ep = pcall(onbd.parse_agent_scan_vie, vie)
  print('parse_agent_scan_vie ok='..tostring(okp)..' err='..tostring(ep))
  if okp and type(parsed)=='table' then
    for k,v in pairs(parsed) do
      print('  parsed.'..k..' = '..(type(v)=='string' and ('hex '..hx(v):sub(1,40)) or tostring(v)))
    end
  elseif okp and parsed~=nil then print('  parsed = '..tostring(parsed)) end
end

print('-- does the controller-side parse read SALT, or use a fixed one? --')
-- build with NO salt attr, see if parse still works (implies controller uses fixed salt)
local attrs_nosalt = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
                 .. string.char(onbd.DATA_TYPE_PROOF) .. proof
                 .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
local okv2,vie2,ve2=pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs_nosalt)
print('build AGEN_AUTH no-salt ok='..tostring(okv2))
if okv2 then
  local okp2, parsed2, ep2 = pcall(onbd.parse_agent_scan_vie, vie2)
  print('parse(no-salt) ok='..tostring(okp2)..' err='..tostring(ep2))
  if okp2 and type(parsed2)=='table' then for k,v in pairs(parsed2) do print('  parsed2.'..k..' = '..tostring(v):sub(1,40)) end end
end
print('INTRO_DONE code='..code)
"""
INTRO = INTRO.replace("%s", json.dumps(CODE), 1)
rc,out,err=b.run("cat > /tmp/_in.lua <<'IN'\n%s\nIN\n/usr/bin/eco /tmp/_in.lua 2>&1; rm -f /tmp/_in.lua"%INTRO,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [4] calc_proof with candidate salts (OFFLINE, no fire) ==")
PROOF = r"""
local onbd=require 'gl.mesh.onbd'
local function hx(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local code='%s'
local fmac='ac8fa9fa8261'
local cands = {
  {'empty', ''},
  {'zeros16', string.rep('\00',16)},
  {'zeros32', string.rep('\00',32)},
  {'GL.iNet', 'GL.iNet'},
  {'gl-mesh', 'gl-mesh'},
  {'Beacon 2','Beacon 2'},
  {'code-itself', code},
  {'fmac-hex', fmac},
  {'cntrmac', '9483c48fcbf7'},
}
for _,c in ipairs(cands) do
  local ok, r, e = pcall(onbd.calc_proof, code, fmac, c[2])
  if ok and type(r)=='string' then
    print(('  [%-10s] proof32=%s'):format(c[1], hx(r)))
  else
    print(('  [%-10s] ERR %s'):format(c[1], tostring(e):sub(1,60)))
  end
end
print('PROOF_DONE')
"""
PROOF = PROOF.replace("%s", json.dumps(CODE), 1)
rc,out,err=b.run("cat > /tmp/_pf.lua <<'PF'\n%s\nPF\n/usr/bin/eco /tmp/_pf.lua 2>&1; rm -f /tmp/_pf.lua"%PROOF,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:200])
b.close()
print("DONE")


