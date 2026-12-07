"""Pure-local Beryl call (no frames fired): pin the VIE byte layout + proof recipe.
[1] build_pubkey_vie_hex with sentinel inputs -> exact VIE packing
[2] build_bh_vie_hex shape
[3] calc_proof arity/outputs with sentinel shared-key + salt + code
[4] dump the FULL 359-byte vendor value to a file for local decode
"""
import sys, os, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
L4 = TEMPLATE[16:]
# vendor TLV at L4[6]: type=0x0b len=0x0167 -> value at L4[9], 359 bytes
assert L4[6] == 0x0b
vlen = L4[7]*256 + L4[8]
vend = L4[9:9+vlen]
print("vendor value len=%d head=%s" % (len(vend), vend[:24].hex()))

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== write vendor value + L4 to files ==")
print(bsh("cat > /tmp/_vend.hex <<'H'\n%s\nH\nwc -c /tmp/_vend.hex" % vend.hex(), t=30))

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

print('== [1] build_pubkey_vie_hex with sentinels ==')
-- try hex-string inputs
local pk = ('%02d'):rep(0)  -- placeholder, replaced below
local okp, r = pcall(onbd.build_pubkey_vie_hex,
    'aa'..string.rep('aa',31) , 'bb'..string.rep('bb',31))
print('hex-arg -> ok=' .. tostring(okp) .. ' out=' .. (type(r)=='string' and (r:sub(1,200)) or tostring(r)))

print('== [2] build_bh_vie_hex shape ==')
local okb, rb = pcall(onbd.build_bh_vie_hex, 'aa', 'bb', 'cc', 'dd')
print('4-arg -> ok=' .. tostring(okb) .. ' out=' .. tostring(rb):sub(1,120))

print('== [3] calc_proof recipe (sentinel key/salt/code) ==')
local key  = string.rep('\x11', 32)
local salt = string.rep('\x22', 32)
local code = '4430'
local function show(label, okv, r) print(label .. ' -> ok=' .. tostring(okv) .. ' out=' .. (type(r)=='string' and hexb(r):sub(1,64) or tostring(r))) end
show('cp(key,salt)',        pcall(onbd.calc_proof, key, salt))
show('cp(key,code)',       pcall(onbd.calc_proof, key, code))
show('cp(key,salt,code)',  pcall(onbd.calc_proof, key, salt, code))
show('cp(key,code,salt)',  pcall(onbd.calc_proof, key, code, salt))
show('cp(key,salt..code)', pcall(onbd.calc_proof, key, salt..code))
-- determinism check (same args -> same out)
local o1, r1 = pcall(onbd.calc_proof, key, salt, code)
local o2, r2 = pcall(onbd.calc_proof, key, salt, code)
print('deterministic=' .. tostring(o1 and o2 and r1==r2))

print('== [4] vendor value bytes (for local decode) ==')
local fh = io.open('/tmp/_vend.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
print('vend bytes=' .. #raw)
print('full=' .. hexb(raw))
"""
print(bsh("cat > /tmp/_ll.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ll.lua 2>&1; rm -f /tmp/_ll.lua" % LUA, t=60))

b.close()
print("\nDONE")
