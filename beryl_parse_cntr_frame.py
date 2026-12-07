"""Decode Beryl's 421B 0x0004 onboarding frames with its OWN i1905 module (cmdu_from + get_tlv)."""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, sniff

b = BerylSSH()
def bsh(cmd, t=120):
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

IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
        cap.append(bytes(p))
sniff(iface=IF,timeout=18,filter="ether proto 0x893a",prn=cb,store=0)
payloads=sorted(set(raw[14:] for raw in cap))
p4=[pl for pl in payloads if pl[:2]==b'\x00\x04']
print("captured %d frames; %d unique payloads; %d are 0x0004" % (len(cap),len(payloads),len(p4)))
if not p4:
    p4=[pl for pl in payloads if len(pl)>100][:1]
pl=p4[0]
print("chosen payload len=%d head=%s" % (len(pl), pl[:24].hex()))
bsh(f"echo {pl.hex()} > /tmp/_p4.hex", t=20)

PARSE = r"""
local i1905=require 'gl.mesh.i1905'
local function hx(s)
  if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end
  return table.concat(t)
end
local f=io.open('/tmp/_p4.hex','r'); local hexstr=f:read('*a'); f:close()
local raw={}
for h in hexstr:gmatch('%x%x') do raw[#raw+1]=string.char(tonumber(h,16)) end
raw=table.concat(raw)
print('payload len='..#raw..' head='..hx(raw:sub(1,24)))
local ok,c,err=pcall(i1905.cmdu_from, raw)
print('cmdu_from ok='..tostring(ok)..' err='..tostring(err))
if ok and c and type(c)=='table' then
  local ctp = c.type or c.cmd_type
  print('cmd_type='..tostring(ctp)..' mid='..tostring(c.mid))
  for t=0,20 do
    local vv=c:get_tlv(t)
    if vv~=nil then
      local disp
      if type(vv)=='string' then
        disp = 'str len='..#vv..' hex='..hx(vv:sub(1,72))
      elseif type(vv)=='table' then
        local parts={}
        for k,val in pairs(vv) do
          parts[#parts+1] = ('%s=%s'):format(tostring(k), type(val)=='string' and (hx(val):sub(1,48)) or tostring(val))
        end
        disp = 'table {'..table.concat(parts,' ')..'}'
      else
        disp = tostring(vv)
      end
      print(('  tlv(%d) type=%s %s'):format(t, type(vv), disp))
    end
  end
end
print('PARSE_DONE')
"""
rc,out,err=b.run("cat > /tmp/_ps.lua <<'PS'\n%s\nPS\n/usr/bin/eco /tmp/_ps.lua 2>&1; rm -f /tmp/_ps.lua"%PARSE,timeout=50)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:250])

b.close()
print("PARSE-PHASE DONE")


