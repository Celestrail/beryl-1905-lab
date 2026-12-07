"""Decode the controller's 400B onboarding blob (I4=18 heartbeat payload) with Beryl's own crypt.
 [0] fresh sniff -> /tmp/_blob.hex
 [1] crypt API signature discovery (pcall error messages reveal expected arg shapes)
 [2] blob structure: attr-marker scan + 16/32B field candidates (salt? pubkey?)
 [3] AES-decrypt variants (code-derived / hkdf keys) - if encrypted, recover plaintext
 [4] cntr_* / agent_scan pcall signatures (what does the controller expect?)
"""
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
    r=G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])); return r.get("result", r.get("error"))

live = rpc("get_onbd_code",{}).get("onbd_code",{})
CODE, REMAIN = live.get("code",""), live.get("remain",0)
print("live code=%s remain=%s" % (CODE, REMAIN))

IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
cap=[]
def cb(p):
    if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
        cap.append(bytes(p))
sniff(iface=IF, timeout=16, filter="ether proto 0x893a", prn=cb, store=0)
payloads = sorted(set(raw[14:] for raw in cap if len(raw) > 100))
blob = None
for pl in payloads:
    i = pl.find(bytes.fromhex("9483c4"))
    if i >= 0:
        import struct as S
        glt = S.unpack('>I', pl[i+3:i+7])[0]
        if glt == 18:
            blob = pl[i+7:]
            break
if blob is None and payloads:
    i = payloads[0].find(bytes.fromhex("9483c4"))
    blob = payloads[0][i+7:] if i >= 0 else None
print("blob len=%d head=%s" % (len(blob) if blob else 0, blob[:32].hex() if blob else "NONE"))
if not blob:
    print("no blob captured - abort"); b.close(); sys.exit()
open(os.path.join(os.getcwd(), "_blob.hex"), "w").write(blob.hex())
bsh("echo %s > /tmp/_blob.hex" % blob.hex(), t=20)

PROBE = r"""
local crypt = require 'gl.mesh.crypt'
local onbd  = require 'gl.mesh.onbd'
local function hx(s)
  if type(s) ~= 'string' then return 'NA('..tostring(s)..')' end
  local t = {} for i=1,#s do t[#t+1] = string.format('%02x', s:byte(i)) end
  return table.concat(t)
end
local f = io.open('/tmp/_blob.hex','r'); local hs = f:read('*a'); f:close()
local blob = {}
for h in hs:gmatch('%x%x') do blob[#blob+1] = string.char(tonumber(h,16)) end
blob = table.concat(blob)
print('blob len=' .. #blob)
local CODE = %s

print('-- [1] crypt signatures via pcall errors --')
for nm, args in pairs({
  hkdf_sha256   = { {'code','salt',32}, {'code','salt'} },
  aes_encrypt   = { {'plaintext','key'}, {'plaintext','key',16}, {'plaintext','key',iv16} },
  aes_decrypt   = { {'ciphertext','key'}, {'ciphertext','key',iv16}, {'ciphertext','key',iv16,tag16} },
  x25519_ecdh   = { {'peer_pub',priv}, {priv,'peer_pub'} },
}) do
  for _, a in ipairs(args) do
    local callargs = {}
    for _, x in ipairs(a) do
      if x == 'code' then callargs[#callargs+1] = CODE
      elseif x == 'salt' then callargs[#callargs+1] = '0123456789abcdef'
      elseif x == 'iv16'  then callargs[#callargs+1] = string.rep('\00',16)
      elseif x == 'tag16' then callargs[#callargs+1] = string.rep('\00',16)
      elseif x == 'priv'  then callargs[#callargs+1] = string.rep('\x07',32)
      elseif x == 'peer_pub' then callargs[#callargs+1] = string.rep('\x08',32)
      elseif x == 'plaintext' then callargs[#callargs+1] = string.rep('A',32)
      elseif x == 'ciphertext' then callargs[#callargs+1] = blob:sub(1,32)
      elseif x == 'key' then callargs[#callargs+1] = CODE:rep(8):sub(1,32)
      else callargs[#callargs+1] = 32 end
    end
    local ok, r, e = pcall(crypt[nm], table.unpack(callargs))
    local desc = ('%s(%s'):format(nm, table.concat(a,','))
    if ok then
      print(('  %s) -> OK ret=%s len=%d head=%s'):format(desc, type(r), #(r or ''), hx(r or '')))
    else
      print(('  %s) -> ERR: %s'):format(desc, tostring(e):sub(1,100)))
    end
  end
end

print('-- [2] blob structure scan (16/32B fields + attr markers) --')
print('  first 64B: ' .. hx(blob:sub(1,64)))
print('  bytes 1-16  : ' .. hx(blob:sub(1,16)))
print('  bytes 17-32 : ' .. hx(blob:sub(17,32)))
print('  bytes 33-64 : ' .. hx(blob:sub(33,64)))
local marks = 0
for i = 1, #blob - 2 do
  local ty = blob:byte(i)
  if ty >= 1 and ty <= 13 then
    local ln = blob:byte(i+1)
    if ln >= 1 and ln <= 300 and i + 1 + ln <= #blob + 1 then
      marks = marks + 1
      if marks <= 20 then
        print(('  off=%d type=%d len=%d payload=%s'):format(i-1, ty, ln, hx(blob:sub(i+2, i+1+ln)):sub(1,32)))
      end
    end
  end
end
print('  plausible attr markers: ' .. marks)

print('-- [3] AES-decrypt variants --')
local function trykey(label, key, iv)
  if type(key) ~= 'string' or key == '' then print('  ['..label..'] SKIP key='..tostring(key)); return end
  for order in ipairs({1,2}) do
    local args
    if order == 1 then args = { blob, key, iv or '' }
    else               args = { key, blob, iv or '' } end
    local ok, r, e = pcall(crypt.aes_decrypt, table.unpack(args))
    if ok and type(r) == 'string' and #r > 0 then
      print(('  [%s] order%d OK len=%d head=%s'):format(label, order, #r, hx(r:sub(1,48))))
      return
    end
  end
  local ok, r, e = pcall(crypt.aes_decrypt, blob, key, '')
  print(('  [%s] fail: %s'):format(label, tostring(e):sub(1,60)))
end
local function hk_try(info, salt, len)
  local ok, k, e = pcall(crypt.hkdf_sha256, CODE, info)
  if ok and type(k) == 'string' then
    print('  hkdf(' .. info .. ') -> len=' .. #k .. ' ' .. hx(k:sub(1,16)))
    trykey('hkdf('..info..')', k:sub(1,16), blob:sub(1,16))
    trykey('hkdf('..info..' full)', k, blob:sub(1,16))
  else
    print('  hkdf(' .. info .. ') ERR ' .. tostring(e):sub(1,70))
  end
end
trykey('code16 iv=blob16', CODE:rep(2):sub(1,16), blob:sub(1,16))
trykey('code32 iv=blob16', CODE:rep(8):sub(1,32), blob:sub(1,16))
trykey('code16 iv=nil', CODE:rep(2):sub(1,16), '')
trykey('code32 iv=nil', CODE:rep(8):sub(1,32), '')
hk_try('gl-mesh', 'gl-mesh', 32)
hk_try('onbd', 'onbd', 32)
hk_try('onboarding', 'onboarding', 32)
hk_try('gl-mesh-onboarding', 'gl-mesh-onboarding', 32)

print('-- [4] cntr_* / agent fns signatures via pcall --')
for _, nm in ipairs({'cntr_init','cntr_set_vies','cntr_trigger_scan','cntr_get_scan_status','cntr_broadcast_pubkey','cntr_verify_agent','cntr_add_node','cntr_add_vie','cntr_add_bh_vie','agent_scan'}) do
  local fn = onbd[nm]
  if type(fn) ~= 'function' then print('  ' .. nm .. ' missing') end
end
local ok, e = pcall(onbd.cntr_init)
print('  cntr_init(0args) -> ' .. tostring(e):sub(1,120))
local ok2, e2 = pcall(onbd.cntr_broadcast_pubkey)
print('  cntr_broadcast_pubkey(0args) -> ' .. tostring(e2):sub(1,120))
local ok3, e3 = pcall(onbd.cntr_verify_agent, 'ac8fa9fa8261', 'dumpt')
print('  cntr_verify_agent(fmac,viehex) -> ' .. tostring(e3):sub(1,120))
local oa_ok, oagent, oae = pcall(require, 'gl.mesh.onbd_agent')
if oa_ok then
  local ok4, e4 = pcall(oagent.agent_scan)
  print('  onbd_agent.agent_scan(0args) -> ' .. tostring(e4):sub(1,120))
end
print('BLOB_DONE')
"""
PROBE = PROBE.replace("%s", json.dumps(CODE), 1)
rc, out, err = b.run("cat > /tmp/_bl.lua <<'BL'\n%s\nBL\n/usr/bin/eco /tmp/_bl.lua 2>&1; rm -f /tmp/_bl.lua" % PROBE, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])
b.close()
print("DONE")


