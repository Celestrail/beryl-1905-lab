"""Four decisive threads in one read-only pass (no wire frames):
 [A] cntr_* signature battery under eco (errors reveal expected args)
 [B] cntr_init() call + before/after filesystem diff (does it write a keypair store?)
 [C] SHA256-keyed AES decrypt of the 403B blob (sha256sum on box + hkdf(code,fmac))
 [D] vendor module introspection: dispatcher byte layout (why AGEN_AUTH frames don't dispatch)
 [E] /var/lib + /etc/amx persistent data dirs (ODL persistent objects: where keys would live)
"""
import os, sys, json, hashlib, time, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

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

blob = open(os.path.join(os.getcwd(), "_blob.hex")).read().strip()
print("blob len=%d (captured earlier; will re-verify staticness)" % (len(blob)//2))
# refresh blob in case the code rolled since capture
bsh("echo %s > /tmp/_blob.hex" % blob, t=20)
print("re-broadcast check:", bsh("sleep 6; cat /var/log/i1905d.log | grep -c 'VENDOR_SPECIFIC'", t=30))

print("== [E] persistent data dirs ==")
print(bsh("ls -la /var/lib/ 2>/dev/null | head -20; find /var/lib -maxdepth 3 -type f 2>/dev/null | head -25; "
          "ls -la /etc/amx/data 2>/dev/null; find /etc/amx -maxdepth 2 -type d 2>/dev/null", t=40))

print("== [A] cntr_* signature battery ==")
SIG = r"""
local onbd = require 'gl.mesh.onbd'
local crypt = require 'gl.mesh.crypt'
local pk = crypt.gen_x25519_key()
local proof = onbd.calc_proof('%s', 'ac8fa9fa8261', '0123456789abcdef')
local cases = {
  {'cntr_init(0)', function() return onbd.cntr_init() end},
  {'cntr_init(pk)', function() return onbd.cntr_init(pk) end},
  {'cntr_init(pk,salt)', function() return onbd.cntr_init(pk, '0123456789abcdef') end},
  {'cntr_set_vies(0)', function() return onbd.cntr_set_vies() end},
  {'cntr_broadcast_pubkey(0)', function() return onbd.cntr_broadcast_pubkey() end},
  {'cntr_broadcast_pubkey(pk)', function() return onbd.cntr_broadcast_pubkey(pk) end},
  {'cntr_trigger_scan(0)', function() return onbd.cntr_trigger_scan() end},
  {'cntr_get_scan_status(0)', function() return onbd.cntr_get_scan_status() end},
  {'cntr_verify_agent(mac,vie)', function() return onbd.cntr_verify_agent('ac8fa9fa8261', proof) end},
  {'cntr_add_node(mac)', function() return onbd.cntr_add_node('ac8fa9fa8261') end},
  {'cntr_add_node(mac,info)', function() return onbd.cntr_add_node('ac8fa9fa8261', {model='Beacon 2'}) end},
  {'cntr_add_node(mac,info,salt)', function() return onbd.cntr_add_node('ac8fa9fa8261', {model='Beacon 2'}, '0123456789abcdef') end},
  {'cntr_handle_probe_event(0)', function() return onbd.cntr_handle_probe_event() end},
  {'cntr_handle_probe_event(bssid,vies)', function() return onbd.cntr_handle_probe_event('MAC_44', {proof}) end},
}
for _,c in ipairs(cases) do
  local ok, r, e = pcall(c[2])
  local rdisp = tostring(r)
  if type(r)=='table' then local parts={} for k,v in pairs(r) do parts[#parts+1]=k..'='..tostring(v) end rdisp='{'..table.concat(parts,' ')..'}' end
  print(('  %-32s -> ok=%-5s ret=%-28s err=%s'):format(c[1], tostring(ok), rdisp:sub(1,32), tostring(e):sub(1,100)))
end
print('SIG_DONE')
"""
SIG = SIG.replace("%s", json.dumps(CODE), 1)
rc, out, err = b.run("cat > /tmp/_sig.lua <<'SG'\n%s\nSG\n/usr/bin/eco /tmp/_sig.lua 2>&1; rm -f /tmp/_sig.lua" % SIG, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [B] cntr_init filesystem diff ==")
pre = bsh("find /tmp /var/lib /etc -type f -newer /tmp/.uci 2>/dev/null | sort | md5sum; find /tmp /var/lib -type f 2>/dev/null | wc -l", t=60)
bsh("cat > /tmp/_init.lua <<'IN'\nIN\n/usr/bin/eco -e \"local onbd=require 'gl.mesh.onbd'; local crypt=require 'gl.mesh.crypt'; local ok,r,e=pcall(onbd.cntr_init); print('init0:',tostring(r),tostring(e)); local pk=crypt.gen_x25519_key(); local ok2,r2,e2=pcall(onbd.cntr_init, pk); print('init1:',tostring(r2),tostring(e2)); local ok3,r3,e3=pcall(onbd.cntr_set_vies, pk, crypt.gen_x25519_key()); print('setvies:',tostring(r3),tostring(e3)); local ok4,r4,e4=pcall(onbd.cntr_trigger_scan); print('trigger:',tostring(r4),tostring(e4))\" 2>&1; rm -f /tmp/_init.lua", t=90)
post = bsh("find /tmp /var/lib /etc -type f -newer /tmp/.uci 2>/dev/null | sort | md5sum; find /tmp /var/lib -type f 2>/dev/null | wc -l", t=60)
print("pre :", pre)
print("post:", post)
newf = bsh("find /tmp /var/lib -type f -mmin -1 2>/dev/null | head -20", t=40)
print("files touched last minute:", newf)

print("== [C] SHA256-keyed AES decrypt of the 403B blob ==")
# gather candidate keys on-box
KEYGEN = r"""
local CODE='%s'
local FMAC='ac8fa9fa8261'
local keys = {}
keys[#keys+1] = {label='sha256(code)',        plain=CODE}
keys[#keys+1] = {label='sha256(code..fmac)',   plain=CODE..FMAC}
keys[#keys+1] = {label='sha256(fmac..code)',   plain=FMAC..CODE}
keys[#keys+1] = {label='sha256(code..CNTRMAC)',plain=CODE..'9483c48fcbf7'}
keys[#keys+1] = {label='sha256(GL.iNet)',      plain='GL.iNet'}
local lines = {}
for _,k in ipairs(keys) do
  lines[#lines+1] = string.format('echo -n %s | sha256sum', string.format("%q", k.plain))
end
-- can't multi-exec here; caller will run each
print('KEYS: ' .. table.concat({k[1] for i,k in ipairs(keys)}, ' | '))
"""
KEYGEN = KEYGEN.replace("%s", json.dumps(CODE), 1)
shas = {}
for label, plain in (("sha256(code)", CODE),
                     ("sha256(code..fmac)", CODE+"ac8fa9fa8261"),
                     ("sha256(fmac..code)", "ac8fa9fa8261"+CODE),
                     ("sha256(code..CNTRMAC)", CODE+"9483c48fcbf7"),
                     ("sha256(GL.iNet)", "GL.iNet")):
    s = bsh('sha256sum <<< "%s" 2>/dev/null || echo -n "%s" | sha256sum' % (plain, plain), t=30)
    m = re.match(r"([0-9a-f]{64})", s)
    shas[label] = m.group(1) if m else None
    print("  %s -> %s" % (label, shas.get(label)))

DEC = r"""
local crypt = require 'gl.mesh.crypt'
local function hx(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local f=io.open('/tmp/_blob.hex','r'); local hs=f:read('*a'); f:close()
local blob={} for h in hs:gmatch('%x%x') do blob[#blob+1]=string.char(tonumber(h,16)) end
blob=table.concat(blob)
local keys = {
  {'sha256(code)32', '%s'},
  {'sha256(code)16',  '%s16'},
  {'sha256(code..fmac)32', '%s'},
  {'sha256(fmac..code)32', '%s'},
  {'sha256(code..CNTRMAC)32', '%s'},
  {'sha256(GL.iNet)32', '%s'},
}
local function ad(ct, key, iv, label)
  for order, args in ipairs({ {ct, key, iv or ''}, {ct, key}, {ct, key:sub(1,16), iv or ''} }) do
    local ok, r, e = pcall(crypt.aes_decrypt, table.unpack(args))
    if ok and type(r)=='string' and #r>0 then
      print(('  [%s] order%d OK len=%d head=%s'):format(label, order, #r, hx(r:sub(1,48))))
      return true
    end
  end
  return false
end
local iv16 = blob:sub(1,16)
for _,k in ipairs(keys) do
  local keyhex = k[2]
  local keybytes = {}
  for h in keyhex:gmatch('%x%x') do keybytes[#keybytes+1]=string.char(tonumber(h,16)) end
  local key = table.concat(keybytes)
  if k[2]:sub(-2)=='16' then
    key = key:sub(1,16)
  end
  print('-- key ' .. k[1] .. ' (' .. #key .. 'B)')
  -- full blob, blob after leading 16B IV, both
  local got = ad(blob, key, '', k[1])
  if not got then got = ad(blob:sub(17), key, '', k[1]..' -iv16') end
  if got then print('  ==> DECRYPTED with ' .. k[1]) break end
end
-- also try GCM-style: 12B nonce + ct (403-12=391 not mult of 16, but try)
print('DONE-C')
"""
DEC = DEC % tuple(v or "00"*32 for v in list(shas.values()) + [shas.get("sha256(GL.iNet)") or "00"*32, shas.get("sha256(GL.iNet)") or "00"*32])
# simpler: build the replacement explicitly
DEC = r"""
local crypt = require 'gl.mesh.crypt'
local function hx(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local f=io.open('/tmp/_blob.hex','r'); local hs=f:read('*a'); f:close()
local blob={} for h in hs:gmatch('%x%x') do blob[#blob+1]=string.char(tonumber(h,16)) end
blob=table.concat(blob)
local keys = {
  {'sha256(code)32', '%s'},
  {'sha256(code..fmac)32', '%s'},
  {'sha256(fmac..code)32', '%s'},
  {'sha256(code..CNTRMAC)32', '%s'},
  {'sha256(GL.iNet)32', '%s'},
}
local function ad(ct, key, label)
  local iv16 = string.rep('\00', 16)
  for order, args in ipairs({ {ct, key}, {ct, key, iv16}, {ct, key:sub(1,16)} }) do
    local ok, r, e = pcall(crypt.aes_decrypt, table.unpack(args))
    if ok and type(r)=='string' and #r>0 then
      print(('  [%s] order%d OK len=%d head=%s'):format(label, order, #r, hx(r:sub(1,48))))
      return true
    end
  end
  return false
end
for _,k in ipairs(keys) do
  local keybytes = {}
  for h in k[2]:gmatch('%x%x') do keybytes[#keybytes+1]=string.char(tonumber(h,16)) end
  local key = table.concat(keybytes)
  print('-- key ' .. k[1])
  if ad(blob, key, k[1]) then print('  ==> DECRYPTED with ' .. k[1]); end
  if ad(blob:sub(17), key, k[1] .. '(skip16B)') then print('  ==> DECRYPTED (skip16) with ' .. k[1]) end
end
print('DONE-C')
"""
DEC = DEC % tuple((shas.get(k) or ("00"*32)) for k in ("sha256(code)","sha256(code..fmac)","sha256(fmac..code)","sha256(code..CNTRMAC)","sha256(GL.iNet)"))
rc, out, err = b.run("cat > /tmp/_dec.lua <<'DC'\n%s\nDC\n/usr/bin/eco /tmp/_dec.lua 2>&1; rm -f /tmp/_dec.lua" % DEC, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [D] vendor dispatcher introspection ==")
VD = r"""
local okv, vendor, ev = pcall(require, 'gl.mesh.vendor')
print('gl.mesh.vendor ok=' .. tostring(okv) .. ' err=' .. tostring(ev))
if okv and type(vendor)=='table' then
  local k={} for kk in pairs(vendor) do k[#k+1]=kk end
  table.sort(k, function(a,bb) return tostring(a)<tostring(bb) end)
  print('vendor keys (' .. #k .. '): ' .. table.concat(k, ' '))
end
-- i1905 cmdu_from parse of a captured controller 0x0004: dump the vendor TLV full value
local i1905=require 'gl.mesh.i1905'
local function hx(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
print('CMDU names: ')
for k2,v2 in pairs(i1905) do if type(k2)=='string' and (k2:match('cmd') or k2:match('tlv') or k2:match('CMDU') or k2:match('TLV')) then print('  ' .. k2 .. '=' .. tostring(v2)) end end
print('VD_DONE')
"""
rc, out, err = b.run("cat > /tmp/_vd.lua <<'VD'\n%s\nVD\n/usr/bin/eco /tmp/_vd.lua 2>&1; rm -f /tmp/_vd.lua" % VD, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

b.close()
print("DONE")


