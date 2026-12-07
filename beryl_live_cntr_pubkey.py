"""Capture Beryl's LIVE CNTR_PUBKEY (pubkey+salt) + build AGEN_AUTH code-join frames.
[1] PC: 15s scapy capture on Ethernet4 -> newest i1905 VENDOR_SPECIFIC from MAC_09
[2] Beryl: parse with onbd module (authoritative), read live onbd_code,
    build AGEN_AUTH VIEs + full i1905 frames for 195 & 193 (agent keypairs on Beryl)
NO frames fired this pass."""
import sys, os, json, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sniff, Ether
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

# --- [1] live capture ---
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("capture iface:", IF)
pkts = sniff(iface=IF, count=400, timeout=15)
live = None
CTR_MAC = "MAC_09"
ctr_mac_b = bytes.fromhex(CTR_MAC.replace(":",""))
for p in pkts:
    raw_b = bytes(p)
    # L2: dst(6) src(6) etype(2) -> check etype 0x893a and src MAC
    if len(raw_b) > 16 and raw_b[12:14] == b'\x89\x3a' and raw_b[6:12] == ctr_mac_b:
        live = raw_b[14:]   # i1905 L4
        l4type = int.from_bytes(raw_b[14:16], 'big')
        print("  live i1905 from Beryl: type=0x%04x l4len=%d" % (l4type, len(raw_b)-14))
        if l4type == 0x0004:
            break
if live is None:
    # fall back: ANY 893a frame
    for p in pkts:
        raw_b = bytes(p)
        if len(raw_b) > 14 and raw_b[12:14] == b'\x89\x3a':
            live = raw_b[14:]
            print("  fallback live i1905 frame src=%s" % raw_b[6:12].hex()); break
if live is None:
    print("NO live i1905 frame captured! i1905d may have stopped broadcasting."); sys.exit(0)

print("\n== [2] push live L4 to Beryl + parse CNTR_PUBKEY authoritatively ==")
print(bsh("cat > /tmp/_live_l4.hex <<'H'\n%s\nH\nwc -c /tmp/_live_l4.hex" % live.hex(), t=30))

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local crypt = require 'gl.mesh.crypt'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

local fh = io.open('/tmp/_live_l4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c)~='table' then print('cmdu_from failed: '..tostring(c)); return end
print('live cmdu type=0x' .. hexb(('%04x'):format(c.type)))

-- pull vendor TLV
local v = c:get_tlv(11)
print('vendor tlv -> ' .. type(v) .. (type(v)=='string' and (' len='..#v) or ''))
if type(v)~='string' then
  -- maybe a table of values
  for k,x in pairs(v or {}) do print('  tlv11['..k..']='..type(x)) end
  return
end
-- find CNTR_PUBKEY VIE via module parser; try hex form first
local okp, pk, salt = pcall(onbd.parse_single_pubkey_vie, v)
print('parse_single_pubkey_vie(v) ok='..tostring(okp))
if okp then print('CTR_PUB='..tostring(hexb(pk))..' CTR_SALT='..tostring(hexb(salt))) end
"""
print(bsh("cat > /tmp/_parse.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_parse.lua 2>&1; rm -f /tmp/_parse.lua" % LUA, t=60))

LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local crypt = require 'gl.mesh.crypt'
local utils = require 'gl.mesh.utils'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local fh = io.open('/tmp/_live_l4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
local ok, c = pcall(i1905.cmdu_from, raw)
local v = c:get_tlv(11)
-- manual walk with correct model: VIEs share the leading OUI(3); each VIE = type(1)+LEN(1)+attrs(LEN)
local OUI = utils.get_gl_mesh_oui()
local body = v:sub(4)   -- strip OUI
local p = 1; local ctr_pk, ctr_salt
while p + 2 <= #body do
  local vt = body:byte(p); local vl = body:byte(p+1); local attrs = body:sub(p+2, p+1+vl)
  if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
    local ap = 1
    while ap + 1 <= #attrs do
      local at = attrs:byte(ap); ap = ap+1
      if at == onbd.DATA_TYPE_PUBKEY then ctr_pk = attrs:sub(ap, ap+31); ap = ap+32
      elseif at == onbd.DATA_TYPE_SALT then ctr_salt = attrs:sub(ap, ap+31); ap = ap+32
      end
    end
    print('CNTR_PUBKEY VIE found: attrs=' .. hexb(attrs):sub(1,40))
  else
    print(('VIE type=%d len=%d head=%s'):format(vt, vl, hexb(attrs):sub(1,16)))
  end
  p = p + 2 + vl
end
print('CTR_PUB=' .. hexb(ctr_pk or ''))
print('CTR_SALT=' .. hexb(ctr_salt or ''))

if not ctr_pk or not ctr_salt then print('FAILED to extract; abort'); return end
local f1 = io.open('/tmp/_ctr_pk.hex','w'); f1:write(hexb(ctr_pk)); f1:close()
local f2 = io.open('/tmp/_ctr_salt.hex','w'); f2:write(hexb(ctr_salt)); f2:close()
print('saved /tmp/_ctr_pk.hex /tmp/_ctr_salt.hex')
"""
print(bsh("cat > /tmp/_parse2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_parse2.lua 2>&1; rm -f /tmp/_parse2.lua" % LUA2, t=60))

b.close()
print("\nDONE (frame build is next pass)")

