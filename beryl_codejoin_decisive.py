"""DECISIVE code-join round. Everything computed on Beryl (its crypto), fired from PC.
Step 1 (Beryl): from the captured 0x0004, manual i1905 TLV walk -> vendor value ->
         slide onbd.parse_single_pubkey_vie over every offset -> CTR_PUBKEY+SALT.
         (calibrated by a build_pubkey_vie_hex sentinel; module's own parser is authoritative)
Step 2 (Beryl, only if keypair found): refresh_onbd_code -> read fresh code ->
         ecdh+calc_proof+build_vie(AGEN_AUTH)+cmdu(SEARCH) -> /tmp/_auth195_v5.hex
Step 3 (PC): read frame hex, L2-wrap, fire x3 over Ethernet4, poll gl-mesh/i1905d.
If step 1 yields nothing -> STOP; firmware pivot. No new wire capture needed."""
import sys, os, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

# stage the corrected 0x0004 L4 on Beryl
L4 = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
print("L4 chars=", len(L4), "head=", L4[:16], "(expect 00000004...)")
bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4, t=30)

LUA_EXTRACT = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end

-- [calibrate] sentinel: known pk/salt -> learn serialized VIE form
local pk = ''; for i=1,32 do pk = pk .. string.format('%02x', i) end        -- 01..20
local sl = ''; for i=0x41,0x60 do sl = sl .. string.format('%02x', i) end    -- 41..60
local o, tv = pcall(onbd.build_pubkey_vie_hex, pk, sl)
if o and type(tv)=='string' then
  print('sentinel len=' .. #tv)
  print('sentinel=' .. tv)
  print('pk@=' .. tostring(tv:find(pk)) .. ' sl@=' .. tostring(tv:find(sl)))
end

-- [extract] real vendor value from captured 0x0004
local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
print('raw L4 bytes=' .. #raw)
-- i1905 L4 header = 8 bytes (xx type mid fid flag); TLVs: type(1) len(2BE) val
local vendor = nil
local p = 9
while p + 2 <= #raw do
  local ty = raw:byte(p); local ln = raw:byte(p+1)*256 + raw:byte(p+2)
  local val = raw:sub(p+3, p+2+ln)
  io.write(string.format('TLV@%d type=%d (0x%02x) len=%d\n', p-1, ty, ty, ln))
  if ty == 11 then vendor = val end
  p = p + 3 + ln
  if p > #raw then break end
end
if vendor == nil then print('NO type-11 vendor TLV found; dumping all TLV heads'); return end
print('vendor value len=' .. #vendor .. ' head=' .. hexb(vendor):sub(1,48))

-- slide the module's own parser over every offset of the vendor value
local found = false
for off = 1, #vendor - 40 do
  local ok2, a1, a2 = pcall(onbd.parse_single_pubkey_vie, vendor:sub(off))
  if ok2 and type(a1)=='string' and #a1==32 and type(a2)=='string' and #a2==32 then
    print('HIT@' .. (off-1) .. ' CTR_PUBKEY=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    io.open('/tmp/_ctr_pk.hex','w'):write(hexb(a1))
    io.open('/tmp/_ctr_salt.hex','w'):write(hexb(a2))
    print('SAVED /tmp/_ctr_pk.hex + /tmp/_ctr_salt.hex')
    found = true
    break
  end
end
if not found then print('NO keypair: parse_single_pubkey_vie hit no 32+32 offset; vendor full=' .. hexb(vendor)) end
"""
print("== STEP 1: keypair extraction ==")
print(bsh("cat > /tmp/_ex.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ex.lua 2>&1; rm -f /tmp/_ex.lua" % LUA_EXTRACT, t=90))

pk   = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUBKEY:", pk or "(none)")
print("CTR_SALT  :", salt or "(none)")

if not (pk and salt and len(pk)==64 and len(salt)==64):
    print("\nKEYPAIR NOT EXTRACTED -> STOP. Firmware pivot next.")
    b.close(); print("DONE"); raise SystemExit(0)

# save locally
open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)

print("\n== STEP 2: refresh code + build AGEN_AUTH frame on Beryl ==")
bsh("ubus call gl-mesh refresh_onbd_code >/dev/null 2>&1", t=20)
time.sleep(1)
code = bsh("ubus call gl-mesh status 2>/dev/null | grep -a '\"code\"' | grep -aoE '[0-9]{4,8}' | head -1").strip()
remain = bsh("ubus call gl-mesh status 2>/dev/null | grep -a 'remain' | grep -aoE '[0-9]+' | head -1").strip()
print("fresh CODE:", code, "remain:", remain)
if not code:
    print("no code -> stop"); b.close(); raise SystemExit(0)

LUA_BUILD = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local crypt = require 'gl.mesh.crypt'
local function hexb(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local function rd(f) local x=io.open(f,'r'); local s=(x and x:read('*a') or ''):gsub('%s',''); if x then x:close() end return s end
local CTR_PUB  = hex2b(rd('/tmp/_ctr_pk.hex'))
local CTR_SALT = hex2b(rd('/tmp/_ctr_salt.hex'))
local CODE = 'CODE_PH'
local AMAC = 'MAC_24'
local fm   = hex2b(AMAC:gsub(':',''))
local o1, apr, apub = pcall(crypt.gen_x25519_key)
if not o1 then print('keygen fail: ' .. tostring(apr)); return end
local o2, skey = pcall(crypt.x25519_ecdh, apr, CTR_PUB)
if not o2 then print('ecdh fail: ' .. tostring(skey)); return end
print('shared_key=' .. hexb(skey))
local o3, proof = pcall(onbd.calc_proof, skey, CTR_SALT, CODE)
if not o3 then print('proof fail: ' .. tostring(proof)); return end
print('proof=' .. hexb(proof))
-- attrs: MAC + AGENT PUBKEY + PROOF + FACTORY_MAC (195)
local attrs = string.char(onbd.DATA_TYPE_MAC) .. fm
  .. string.char(onbd.DATA_TYPE_PUBKEY) .. apub
  .. string.char(onbd.DATA_TYPE_PROOF) .. proof
  .. string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fm
local ov, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
if not ov or type(vie)~='string' then print('build_vie fail: ' .. tostring(vie)); return end
print('agen_auth vie len=' .. #vie .. ' head=' .. hexb(vie):sub(1,32))
local ob, cmd = pcall(i1905.cmdu_new, i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x5A5A)
if not ob or type(cmd)~='table' then print('cmdu_new fail: ' .. tostring(cmd)); return end
cmd:set_src(AMAC)
cmd:set_dest('MAC_03')
cmd:set_fid(0); cmd:set_last_fragment(true); cmd:set_relay_mcast(true)
pcall(function() cmd:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fm) end)
pcall(function() cmd:add_tlv_u8(i1905.TLV_TYPE_SEARCHED_ROLE, 0) end)
cmd:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, vie)
local op, pkt = pcall(function() return cmd:pack() end)
if not op or type(pkt)~='string' then print('pack fail: ' .. tostring(pkt)); return end
print('FRAME len=' .. #pkt .. ' head=' .. hexb(pkt):sub(1,32))
io.open('/tmp/_auth195_v5.hex','w'):write(hexb(pkt))
print('saved /tmp/_auth195_v5.hex')
"""
LUA_BUILD = LUA_BUILD.replace("CODE_PH", code)
bsh("cat > /tmp/_bld.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_bld.lua 2>&1; rm -f /tmp/_bld.lua" % LUA_BUILD, t=90)
framehex = bsh("cat /tmp/_auth195_v5.hex 2>/dev/null").strip()
print("frame hex:", (framehex[:80] + "...") if framehex else "(none)")
if not framehex:
    print("FRAME NOT BUILT -> STOP"); b.close(); raise SystemExit(0)

print("\n== STEP 3: fire x3 over Ethernet4, then poll ==")
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np_ = r"C:\Program Files\Npcap\W64"
if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
from scapy.all import conf, sendp, Ether, Raw
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("fire iface:", IF)
# framehex is i1905 L4 (starts 0000 0007...). L2 = Ether(dst=mcast, src=195mac, type=0x893a)/Raw
f = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(framehex))
for i in range(3):
    sendp(f, iface=IF, loop=0, verbose=False); time.sleep(1.5)
print("fired 3x")
time.sleep(6)
print("-- gl-mesh onboarding reaction --")
print(bsh("grep -aiE 'probe|candidate|agen_auth|adding agent|add nodes|PRECONFIG|onboard' /var/log/gl-mesh 2>/dev/null | tail -14"))
print("-- i1905d RX of our AGEN_AUTH --")
print(bsh("grep -aiE 'e0:1f:2b|0x0007' /var/log/i1905d.log 2>/dev/null | tail -6"))
print("-- onbd_scan_status / node_add / wps --")
print(bsh("ubus call gl-mesh onbd_scan_status 2>&1 | head -8; ubus call gl-mesh status 2>/dev/null | grep -aE 'node_add|onbd_scan|\"wps\"' | head -6"))

b.close()
print("\nDONE")

