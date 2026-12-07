"""DECISIVE keypair round: locate GL OUI in raw 0x0004, brute-slide Beryl's own
parse_single_pubkey_vie over the vendor value. If hit -> build + fire AGEN_AUTH
(code-join) in the SAME pass, before onbd_code expires. If no hit -> STOP, firmware."""
import sys, os, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

L4 = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
# find GL OUI 9483c4 -> vendor value start (bytes after it, 1-indexed sub)
o = L4.find("9483c4")
print("L4 len(chars)=", len(L4), "| GL OUI at char=", o, "byte=", o//2 if o>=0 else None)
if o < 0:
    print("GL OUI NOT in this 0x0004 -> vendor value absent; firmware pivot."); sys.exit(0)

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== push 0x0004 L4 + extract keypair (OUI-anchored brute slide) ==")
print(bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4, t=30))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local function hexb(s)
  if type(s) ~= 'string' then return 'NA' end
  local t = {}
  for i=1,#s do t[#t+1] = string.format('%02x', s:byte(i)) end
  return table.concat(t)
end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
-- locate GL OUI (94 83 c4) in raw bytes
local OUI = '9483c4'
local pos = (raw:lower():find('9483c4') or 0)
if pos == 0 then print('GL OUI not found in raw'); return end
print('OUI at byte ' .. pos)
local v = raw:sub(pos)
print('vendor value len=' .. #v)
print('vendor head=' .. hexb(v):sub(1,96))
-- brute-slide parse_single_pubkey_vie over every start offset of v
local found = false
for off = 1, math.min(#v - 40, 64) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, v:sub(off))
  if o and type(a1)=='string' and type(a2)=='string' and #a1==32 and #a2==32 then
    print('HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    io.open('/tmp/_ctr_pk.hex','w'):write(hexb(a1))
    io.open('/tmp/_ctr_salt.hex','w'):write(hexb(a2))
    print('SAVED')
    found = true
    break
  end
end
if not found then print('NO keypair hit via parse_single_pubkey_vie (OUI-anchored)') end
"""
out = bsh("cat > /tmp/_ex.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ex.lua 2>&1; rm -f /tmp/_ex.lua" % LUA, t=60)
print(out)

pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUB :", pk or "(none)")
print("CTR_SALT:", salt or "(none)")

if pk and salt:
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)
    print("\n== BUILD + FIRE AGEN_AUTH code-join (195) on Beryl, before code expires ==")
    # read live code now
    code = bsh("ubus call gl-mesh status 2>/dev/null | grep -a '\"code\"' | grep -aoE '[0-9]{4,8}' | head -1").strip()
    print("live code:", code or "(none)")
    if not code: code = "0000"
    FLUA = r"""
    package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
    package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
    local onbd = require 'gl.mesh.onbd'
    local i1905 = require 'gl.mesh.i1905'
    local crypt = require 'gl.mesh.crypt'
    local function hexb(s) if type(s)~='string' then return 'NA' end
      local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
    local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
    local CTR_PUB = hex2b('%PK%')
    local CTR_SALT= hex2b('%SALT%')
    local CODE = '%CODE%'
    local AGENT_MAC='MAC_24'
    local fm = hex2b(AGENT_MAC:gsub(':',''))
    local o1, apriv, apub = pcall(crypt.gen_x25519_key)
    if not o1 then print('keygen fail'); return end
    local o2, skey = pcall(crypt.x25519_ecdh, apriv, CTR_PUB)
    if not o2 then print('ecdh fail: '..tostring(skey)); return end
    print('shared_key=' .. hexb(skey))
    local o3, proof = pcall(onbd.calc_proof, skey, CTR_SALT, CODE)
    if not o3 then print('proof fail: '..tostring(proof)); return end
    print('proof=' .. hexb(proof))
    -- AGEN_AUTH VIE attrs (from agent blueprint): MAC + PUBKEY + PROOF + FACTORY_MAC
    local attrs = string.char(onbd.DATA_TYPE_MAC) .. fm
                .. string.char(onbd.DATA_TYPE_PUBKEY) .. apub
                .. string.char(onbd.DATA_TYPE_PROOF) .. proof
                .. string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fm
    local ov, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
    if not ov then print('build_vie fail: '..tostring(vie)); return end
    print('agen_auth vie len=' .. #vie)
    local ob, cmd = pcall(i1905.cmdu_new, i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x5A5A)
    if not ob then print('cmdu_new fail: '..tostring(cmd)); return end
    cmd:set_src(AGENT_MAC)
    cmd:set_dest('MAC_03')
    cmd:set_fid(0); cmd:set_last_fragment(true); cmd:set_relay_mcast(true)
    pcall(function() cmd:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fm) end)
    pcall(function() cmd:add_tlv_u8(i1905.TLV_TYPE_SEARCHED_ROLE, 0) end)
    cmd:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, vie)
    local op, pkt = pcall(function() return cmd:pack() end)
    if not op then print('pack fail: '..tostring(pkt)); return end
    print('FRAME len=' .. #pkt .. ' head=' .. hexb(pkt):sub(1,32))
    io.open('/tmp/_agen_auth195.hex','w'):write(hexb(pkt))
    print('saved /tmp/_agen_auth195.hex')
    """
    FLUA = FLUA.replace("%PK%", pk).replace("%SALT%", salt).replace("%CODE%", code)
    print(bsh("cat > /tmp/_fire.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_fire.lua 2>&1; rm -f /tmp/_fire.lua" % FLUA, t=60))
    print("\n== frame hex (to fire from PC over Ethernet4) ==")
    print(bsh("cat /tmp/_agen_auth195.hex 2>/dev/null").strip() or "(none)")

print("\n== current onbd_code (for reference) ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

