"""Full structural analysis of the 403B controller heartbeat blob (I4=18 = MSG_TYPE_HEARTBEAT).
 [1] complete 16B-row hexdump of the blob
 [2] search for live code '5678'/hex, MACs, repeated 16B/32B patterns, printable runs
 [3] candidate field layouts (remain u32? salt@? pubkey@? code@?) vs live get_onbd_code values
 [4] hkdf(code,salt)-derived AES key vs blob: try aes_decrypt with (ct, key, iv) 3-arg forms
 [5] finish cntr_verify_agent / calc_proof signature probing (safe, no fire)
"""
import os, sys, json, hashlib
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

blob = open(os.path.join(os.getcwd(), "_blob.hex"), "r").read().strip()
if len(blob) < 800:
    # recapture quickly
    from scapy.all import conf, Ether, sniff
    IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
    cap=[]
    def cb(p):
        if p.haslayer(Ether) and p[Ether].type==0x893a and p[Ether].src in {"MAC_09","MAC_08"}:
            cap.append(bytes(p))
    sniff(iface=IF, timeout=15, filter="ether proto 0x893a", prn=cb, store=0)
    for raw in cap:
        pl = raw[14:]
        i = pl.find(bytes.fromhex("9483c4"))
        if i >= 0:
            import struct as S
            glt = S.unpack('>I', pl[i+3:i+7])[0]
            if glt == 18:
                blob = pl[i+7:].hex()
                open(os.path.join(os.getcwd(), "_blob.hex"), "w").write(blob)
                bsh("echo %s > /tmp/_blob.hex" % blob, t=20)
                break
print("blob len=%d" % (len(blob)//2))

print("== [1] full hexdump ==")
rows = [blob[i:i+32] for i in range(0, len(blob), 32)]
for ri, row in enumerate(rows):
    bts = bytes.fromhex(row + '0'*(32-len(row)))
    print("  %4d  %s  %s" % (ri*16, row, ''.join(chr(c) if 32<=c<127 else '.' for c in bts[:min(16, len(row)//2)])))

print("== [2] content searches ==")
bh = bytes.fromhex(blob)
code_ascii = CODE.encode() if CODE else b""
print("  code ascii %r in blob: %s" % (CODE, code_ascii in bh))
print("  code hex-rev (%s) in blob: %s" % (CODE, bytes([int(CODE[i:i+2],16) for i in range(0,4,2)]) in bh))
print("  193 fmac ascii 'ac8fa9fa8261': %s" % (b'ac8fa9fa8261' in bh))
print("  195 fmac ascii 'e01f2bd1b381': %s" % (b'e01f2bd1b381' in bh))
# printable runs >= 4
i = 0
printable_runs = []
while i < len(bh):
    if 32 <= bh[i] < 127:
        j = i
        while j < len(bh) and 32 <= bh[j] < 127:
            j += 1
        if j - i >= 4:
            printable_runs.append((i, bh[i:j].decode()))
        i = j
    else:
        i += 1
print("  printable runs: %s" % printable_runs[:10])
# 32B field entropy check: first 32B windows that look random-ish (likely key material)
import collections
def entropy(bs):
    c = collections.Counter(bs); n = len(bs)
    return -sum((v/n)*log2(v/n) for v in c.values()) if bs else 0
def log2(x): return x.bit_length() - (x.bit_length() - 1)
# simple
import math
def log2f(x): return math.log2(x)
def entropy2(bs):
    c = collections.Counter(bs); n = len(bs)
    return -sum((v/n)*log2f(v/n) for v in c.values()) if bs else 0
print("  entropy per 32B window (high=random/key-like):")
for off in range(0, len(bh)-31, 16):
    print("    off=%3d ent=%.2f head=%s" % (off, entropy2(bh[off:off+32]), bh[off:off+8].hex()))

print("== [3] field-layout candidates vs live values ==")
import struct as S
remain_b = int(REMAIN).to_bytes(4, 'big').hex()
code_num_b = int(CODE).to_bytes(4, 'big').hex() if CODE.isdigit() else ""
blob_u32 = S.unpack('>II', bh[:8])
print("  blob u32[0]=%d (remain=%s), u32[1]=%d | code=%s remain=%s" % (blob_u32[0], REMAIN, blob_u32[1], CODE, REMAIN))
# is remain near u32[0]? GL may keep a rolling window
print("  |u32[0]-remain| = %d" % abs(blob_u32[0]-int(REMAIN)))
# search whole blob for remain value
for off in range(0, len(bh)-4):
    v = S.unpack('>I', bh[off:off+4])[0]
    if abs(v - int(REMAIN)) <= 5:
        print("  >> remain value %d found at off=%d" % (v, off))
    if CODE.isdigit():
        v2 = S.unpack('>I', bh[off:off+4])[0]
        if abs(v2 - int(CODE)) <= 5:
            print("  >> code value %d found at off=%d" % (v2, off))

print("== [4] AES decrypt with code-derived keys (proper signatures) ==")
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
local CODE = %s

-- aes_decrypt: 3-arg (ct,key,iv) and 2-arg variants
local function ad(label, args)
  local ok, r, e = pcall(crypt.aes_decrypt, table.unpack(args))
  if ok and type(r) == 'string' and #r > 0 then
    print(('  [%s] OK len=%d head=%s'):format(label, #r, hx(r:sub(1,48))))
  else
    print(('  [%s] fail: %s'):format(label, tostring(e):sub(1,90)))
  end
end
local k16a = string.rep(CODE, 4):sub(1,16)
local k32  = string.rep(CODE, 8):sub(1,32)
local iv16 = blob:sub(1,16)
local iv32 = blob:sub(1,32)
ad('2arg (ct,k16)', {blob, k16a})
ad('3arg (ct,k16,iv16=blob)', {blob, k16a, iv16})
ad('3arg (ct,k32,iv16=blob)', {blob, k32, iv16})
ad('3arg (ct,k16,iv32)', {blob, k16a, iv32})
-- hkdf keys
for _, info in ipairs({ 'gl-mesh', 'onbd', 'gl-mesh-onboarding', 'heartbeat', CODE, 'x25519', 'pairing' }) do
  local okk, kk, ek = pcall(crypt.hkdf_sha256, CODE, tostring(info))
  if okk and type(kk) == 'string' then
    print(string.format('  hkdf(code,%s) len=%d head=%s', tostring(info), #kk, hx(kk:sub(1,16))))
    ad(('hkdf(%s),k32,iv=blob16'):format(tostring(info)), {blob, kk, iv16})
    ad(('hkdf(%s),k16,iv=blob17-32'):format(tostring(info)), {blob:sub(17), kk:sub(1,16), blob:sub(17,32)})
  end
end
-- maybe the blob is plain (not encrypted): first 4B = u32 counter + 16B salt + 32B pubkey?
print('  bytes0-3  : ' .. hx(blob:sub(1,4)))
print('  bytes4-19 : ' .. hx(blob:sub(5,20)))
print('  bytes20-51: ' .. hx(blob:sub(21,52)))
print('  bytes52-83: ' .. hx(blob:sub(53,84)))
-- [5] calc_proof with blob-derived salts
local function cp(salt)
  local ok, r, e = pcall(onbd.calc_proof, CODE, 'ac8fa9fa8261', salt)
  if ok and type(r) == 'string' then return r end
  return nil
end
for off in {1, 5, 17, 21, 33, 53} do
  local salt = blob:sub(off, off+15)
  local p = cp(salt)
  if p then
    -- does this proof appear anywhere in the blob?
    local found = blob:find(p, 1, true)
    print(('  calc_proof(code,193,salt@%d) = %s | in-blob=%s'):format(off-1, hx(p:sub(1,16)), found and ('off='..found) or 'no'))
  end
end
print('BLOB_DONE')
"""
PROBE = PROBE.replace("%s", json.dumps(CODE), 1)
rc, out, err = b.run("cat > /tmp/_bl2.lua <<'BL'\n%s\nBL\n/usr/bin/eco /tmp/_bl2.lua 2>&1; rm -f /tmp/_bl2.lua" % PROBE, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])
b.close()
print("DONE")


