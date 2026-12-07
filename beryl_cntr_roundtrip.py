"""Definitive CNTR_PUBKEY+SALT extraction, no more byte guessing.
PC: capture Beryl's LIVE 0x0004 VENDOR_SPECIFIC (from MAC_09) on Ethernet4.
Beryl: (a) round-trip build_pubkey_vie_hex -> parse_single_pubkey_vie to learn the exact
       byte contract + accepted slice; (b) apply it to the live 0x0004 vendor blob.
Read-only (no frames FIRED, capture+parse only)."""
import sys, os, json
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sniff
from beryl_ssh import BerylSSH

CTR = "MAC_09"
ctr_mac_b = bytes.fromhex(CTR.replace(":",""))
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("capture iface:", IF)
pkts = sniff(iface=IF, count=500, timeout=20)
live4 = None
seen4 = 0
for p in pkts:
    rb = bytes(p)
    if len(rb) > 16 and rb[12:14] == b'\x89\x3a' and rb[6:12] == ctr_mac_b:
        l4t = int.from_bytes(rb[14:16], "big")
        if l4t == 0x0004:
            seen4 += 1
            live4 = rb[14:]
print("0x0004 frames from Beryl:", seen4, "| last len:", len(live4 or b''))
if live4 is None:
    print("No live 0x0004 captured (Beryl may be quiet). Falling back: still run round-trip on Beryl.")

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

if live4 is not None:
    print("\n== push live 0x0004 L4 to Beryl ==")
    print(bsh("cat > /tmp/_v4.hex <<'H'\n%s\nH\nwc -c /tmp/_v4.hex" % live4.hex(), t=30))

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local hex2b = function(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end

print('========== [A] round-trip contract: build -> parse ==========')
local kp = ('%02d'):format(0x33) .. string.rep('33', 62)  -- 32B pubkey hex
local ks = ('%02d'):format(0x77) .. string.rep('77', 62)  -- 32B salt hex
local okb, bvie = pcall(onbd.build_pubkey_vie_hex, kp, ks)
print('build ok=' .. tostring(okb))
print('bvie chars=' .. tostring(bvie and #bvie))
print('bvie=' .. tostring(bvie))
local bbin = bvie and hex2b(bvie)
if bbin then
  for _, slice in ipairs({ bbin, bbin:sub(2), bbin:sub(3), bbin:sub(4), bbin:sub(5), bbin:sub(6), bbin:sub(10) }) do
    local okp, p1, p2 = pcall(onbd.parse_single_pubkey_vie, slice)
    if okp and p1 and p2 then
      print(('  slice@%d -> parse OK  pk=%s salt=%s'):format(#slice==0 and 0 or 0, hexb(p1), hexb(p2)))
    end
  end
  -- also try the hex-string form the parser may prefer
  local okq, q1, q2 = pcall(onbd.parse_single_pubkey_vie, bvie)
  print('  bvie(hex string) -> parse ok=' .. tostring(okq) .. ' pk=' .. tostring(q1 and hexb(q1) or q1) .. ' salt=' .. tostring(q2 and hexb(q2) or q2))
  local okr, r1, r2 = pcall(onbd.parse_single_pubkey_vie, bbin)
  print('  bvie(bin)        -> parse ok=' .. tostring(okr) .. ' pk=' .. tostring(r1 and hexb(r1) or r1) .. ' salt=' .. tostring(r2 and hexb(r2) or r2))
end

print('========== [B] parse LIVE 0x0004 vendor blob ==========')
local fh = io.open('/tmp/_v4.hex','r'); local hx = fh and (fh:read('*a') or ''):gsub('%s','') or ''; fh and fh:close()
if hx == '' then print('  (no /tmp/_v4.hex live capture)') return end
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c)~='table' then print('  cmdu_from failed: ' .. tostring(c)); return end
print('  live cmdu type=0x' .. hexb(('%04x'):format(c.type)))
local v = c:get_tlv(11)
print('  vendor tlv type=' .. type(v) .. (type(v)=='string' and (' len='..#v) or ''))
if type(v)~='string' then for k,x in pairs(v or {}) do print('    ['..k..']='..tostring(x)) end return end
-- walk VIEs; OUI shared at front (3B). Each VIE = OUI_TYPE(1)+VIE_LEN(2BE)+attrs(VIE_LEN)
local OUI = v:sub(1,3)
print('  OUI=' .. hexb(OUI))
local p = 4; local vi = 0
while p + 3 <= #v do
  local vt = v:byte(p); local vl = v:byte(p+1)*256 + v:byte(p+2)
  local attrs = v:sub(p+3, p+2+vl)
  vi = vi + 1
  io.write(string.format('  VIE[%d] type=%d (0x%02x) len=%d', vi, vt, vt, vl))
  if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
    print('   <-- CNTR_PUBKEY, attrs=' .. hexb(attrs):sub(1,40))
    -- attrs = DATA_TYPE_PUBKEY(1)+32B + DATA_TYPE_SALT(2)+32B ; try parse
    local okx, x1, x2 = pcall(onbd.parse_single_pubkey_vie, v:sub(p-1, p+2+vl))  -- include OUI_TYPE..
    print('    parse(vie w/o OUI) ok=' .. tostring(okx) .. ' pk=' .. tostring(x1 and hexb(x1) or x1))
  else
    print('   head=' .. hexb(attrs):sub(1,24))
  end
  p = p + 3 + vl
end
"""
print("\n== run Beryl round-trip + live parse ==")
print(bsh("cat > /tmp/_rt.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_rt.lua 2>&1; rm -f /tmp/_rt.lua" % LUA, t=60))

b.close()
print("\nDONE")

