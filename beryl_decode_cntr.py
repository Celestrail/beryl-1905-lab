"""Decode Beryl's OWN 0x0004 onboarding frames with its own i1905 module (no byte-order guessing).
 [1] PC sniff: capture Beryl 0x0004 VENDOR_SPECIFIC frames (raw bytes), hex-dump unique payloads
 [2] Beryl: introspect gl.mesh.i1905 decode/parse entry points (function list + cmdu/TLV API)
 [3] Beryl: decode each captured payload via its own module -> gl_ie = OUI + gl_type + attrs (SALT? PUBKEY?)
 [4] REBUILD both beacons' AGEN_AUTH proof frames with the controller's REAL salt/pubkey,
     then fire one controlled burst + trigger scan -> watch for 'pending auth' / 'PRECONFIG' / 'add node'
 [5] verdict: wpslist, mesh_node, onbd_code, gl-mesh log lines"""
import os, sys, json, hashlib, time, threading, struct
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

print("== [1] capture Beryl 0x0004 frames ==")
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
        cap.append(bytes(p))
sniff(iface=IF,timeout=20,filter="ether proto 0x893a",prn=cb,store=0)
print("captured %d frames" % len(cap))
uniq={}
for raw in cap:
    key=bytes.fromhex(raw.hex())  # full frame
    uniq[raw[14:]] = uniq.get(raw[14:],0)+1  # from i1905 payload (skip Ethernet 14B)
payloads=sorted(set(uniq))
print("unique i1905 payloads: %d" % len(payloads))
for pl in payloads[:6]:
    print("  len=%d head=%s" % (len(pl), pl[:32].hex()))
# pick payloads starting with cmd_type 0x0004
p4=[pl for pl in payloads if pl[:2]==b'\x00\x04']
print("0x0004 payloads:", len(p4))

print("== [2] i1905 module decode API ==")
API = r"""
local i1905=require 'gl.mesh.i1905'
for k,v in pairs(i1905) do
  if type(v)=='function' then print('  fn: '..k) end
end
-- also cmdu object methods: build a dummy cmdu and list its methods
local c=i1905.cmdu_new(i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0x0100)
local mt=getmetatable(c)
if mt and mt.__index then for k2 in pairs(mt.__index) do print('  cmdu method: '..tostring(k2)) end end
print('API_DONE')
"""
rc,out,err=b.run("cat > /tmp/_api.lua <<'API'\n%s\nAPI\n/usr/bin/eco /tmp/_api.lua 2>&1; rm -f /tmp/_api.lua"%API,timeout=50)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:200])

print("== [3] decode controller payloads with Beryl's own module ==")
# save each payload to a hex file on Beryl, decode via i1905 cmdu parse if available
for i, pl in enumerate(p4[:3]):
    open("_ctrl_%d.hex" % i, "w").write(pl.hex())
    bsh("echo %s > /tmp/_cp%d.hex" % (pl.hex(), i), t=15)
DEC = r"""
local i1905=require 'gl.mesh.i1905'
local onbd=require 'gl.mesh.onbd'
local function hx(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
-- read a payload file, decode as cmdu
local function loadf(p) local f=io.open(p,'r'); if not f then return nil end local s=f:read('*a'); f:close() local t={} for h in s:gmatch('%x%x') do t[#t+1]=string.char(tonumber(h,16)) end return table.concat(t) end
local raw=loadf('@@PATH@@')
if not raw then print('NOFILE') os.exit(0) end
print('payload len='..#raw)
-- strategy 1: if module has cmdu decode/parse, use it
local okm, mod = pcall(function()
  -- try common entry names
  if i1905.decode then return i1905.decode(raw) end
  if i1905.cmdu_decode then return i1905.cmdu_decode(raw) end
  if i1905.parse then return i1905.parse(raw) end
  return nil
end)
if okm and mod and mod ~= nil then
  print('decoded via module: type='..type(mod))
  if type(mod)=='table' then
    for k,v in pairs(mod) do print('  .%s = %s' % (k, type(v)=='string' and ('hex '..hx(v)) or tostring(v))) end
  else print('  -> '..tostring(mod)) end
else
  print('no module decode fn; manual walk')
  end
-- manual walk: i1905 cmdu = u16 cmd_type, u16 msg_id, u8 flags, u8 frag, [tlvs...]
local cmd=string.unpack('>H', raw:sub(1,2))
local mid=string.unpack('>H', raw:sub(3,4))
local off=5
local ntlv=0
while off+4 <= #raw do
  local t=raw:byte(off); off=off+1
  if t==0 then break end
  local tl = string.unpack('>H', raw:sub(off, off+1))  -- len u16 BE after type
  off=off+2
  local val=raw:sub(off, off+tl-1); off=off+tl
  ntlv=ntlv+1
  if t==11 then -- vendor specific
    local oui=val:sub(1,3)
    print(('TLV#%d VENDOR oui=%s rest=%s'):format(ntlv, hx(oui), hx(val:sub(4))))
    -- GL gl_ie: after OUI: I4 gl_type? or dd...? dump both hypotheses
    local rest=val:sub(4)
    if #rest>=8 then
      local h1=string.unpack('>I', rest:sub(1,4))
      local h2=string.unpack('>I', rest:sub(5,8))
      print(('    hypo A: I4=%d then I4=%d | bytes5-16=%s'):format(h1, h2, hx(rest:sub(5,16))))
    end
  else
    print(('TLV#%d type=%d len=%d val=%s'):format(ntlv, t, tl, hx(val:sub(1,16))))
  end
  if ntlv>25 then break end
end
print('DECODE_DONE')
"""
import struct as P
for i in range(3):
    DEC2 = DEC.replace("@@PATH@@", "/tmp/_cp%d.hex" % i)
    rc,out,err=b.run("cat > /tmp/_dc.lua <<'DC'\n%s\nDC\n/usr/bin/eco /tmp/_dc.lua 2>&1; rm -f /tmp/_dc.lua"%DEC2,timeout=50)
    print("--- payload %d ---" % i)
    print(out if out.strip() else "(empty)")

b.close()
print("PHASE-A DONE (payloads staged at /tmp/_cp*.hex; fire phase runs after salt/pubkey known)")


