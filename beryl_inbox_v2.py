"""Decisive: in-box 0x0004 capture + module-pinned VIE layout + keypair check.
[1] tcpdump-mini on eth1 (diag stderr first, then capture) -> live 0x0004 L4
[2] Beryl Lua: build a SYNTHETIC 0x0004 (known pubkey/salt) via i1905 module -> pin layout
[3] parse live 0x0004 with the pinned layout -> CNTR_PUBKEY/SALT or NONE
[4] live onbd_code
Read-only except tcpdump capture. No frames fired."""
import sys, os, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=45):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] tcpdump-mini diag (why 0 lines before?) ==")
print(bsh("timeout 8 tcpdump -i eth1 -c 2 -s 300 2>&1 | head -15", t=30))

print("\n== [2] in-box capture: 12s, keep 0x0004 frames (hex dump) ==")
cap = bsh(
    "timeout 12 tcpdump -i eth1 -c 200 -s 300 -e -X ether 2>/tmp/_td.err >/dev/null; "
    "echo td_exit=$?; head -3 /tmp/_td.err 2>/dev/null; "
    "grep -ac '89 3a' /dev/null 2>/dev/null; echo done", t=30)
print(cap)
# re-run writing to a file (tcpdump-mini stdout capture may be flaky through ssh exec)
bsh("( timeout 12 tcpdump -i eth1 -c 200 -s 300 -e -X ether > /tmp/_cap2.txt 2>/tmp/_td2.err ); wc -l /tmp/_cap2.txt; grep -ac '89 3a' /tmp/_cap2.txt", t=30)
frame = bsh("awk '/89 3a/{found=1} found{print} found && /00 04/{blk=1} blk && /00 00/{c++; if(c>0 && /$/{found=0}}"
            "found{ }' /tmp/_cap2.txt 2>/dev/null | head -5", t=30)
# simpler: dump lines around each '89 3a' occurrence
near = bsh("grep -an '89 3a' /tmp/_cap2.txt | head -6", t=30)
print("893a hits:", near if near else "(none)")

print("\n== [3] Beryl Lua: synthetic 0x0004 builder -> pin layout, then parse live if captured ==")
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local utils = require 'gl.mesh.utils'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end

-- A) synthetic reference: i1905 0x0004 carrying CNTR_PUBKEY VIE with known bytes
local pk  = string.rep('\x42', 32)
local salt= string.rep('\x7a', 32)
-- attrs for i1905 VIE per onbd pool: DATA_TYPE(1)+LEN(1)+val  (SUBTYPE form from build_pubkey_vie_hex:
--  WLAN IE = OUI+OUI_TYPE+sub(1)+len(1)+val, so i1905 VIE attrs likely same sub+len form)
local attrs = string.pack('B', onbd.DATA_TYPE_PUBKEY)..pk
           .. string.pack('B', onbd.DATA_TYPE_SALT)..salt
local ov, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_CNTR_PUBKEY, attrs)
print('build_vie ok='..tostring(ov))
if ov then
  print('i1905 VIE len='..#vie..' full='..hexb(vie))
end
local oc, cmd = pcall(i1905.cmdu_new, i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0x1234)
if oc and cmd and vie then
  pcall(function() cmd:set_src('MAC_09') end)
  pcall(function() cmd:set_dest('MAC_03') end)
  cmd:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, vie)
  local op, pkt = pcall(function() return cmd:pack() end)
  if op then print('REF_FRAME len='..#pkt..' hex='..hexb(pkt)) end
end

-- B) if a live 0x0004 was captured to /tmp/_live4b.hex, parse it
local fh = io.open('/tmp/_live4b.hex','r'); local hx = fh and (fh:read('*a') or ''):gsub('%s','') or ''
if fh then fh:close() end
if hx == '' then
  print('NO live 0x0004 captured this pass')
  return
end
local raw = hx:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)
local ok, c = pcall(i1905.cmdu_from, raw)
print('live cmdu_from ok='..tostring(ok))
if ok then
  local v = c:get_tlv(11)
  print('vendor tlv type='..type(v)..(type(v)=='string' and (' len='..#v) or ''))
  if type(v)=='string' then
    -- walk: OUI(3)+OUI_TYPE(1)+[SUB(1)+LEN(1)+val]*  per the ref layout
    print('vendor head='..hexb(v):sub(1,48))
    local p = 4; local pk2, salt2
    while p + 3 <= #v do
      local st = v:byte(p); local ln = v:byte(p+1)
      local val = v:sub(p+2, p+1+ln)
      io.write(string.format('  attr st=%d len=%d', st, ln))
      if st == onbd.DATA_TYPE_PUBKEY then pk2 = val
      elseif st == onbd.DATA_TYPE_SALT then salt2 = val end
      print(' head='..hexb(val):sub(1,16))
      p = p + 2 + ln
    end
    print('HAVE_KEYPAIR='..tostring(pk2~=nil and salt2~=nil))
    print('CTR_PUB ='..(pk2 and hexb(pk2) or '(none)'))
    print('CTR_SALT= '..(salt2 and hexb(salt2) or '(none)'))
  end
end
"""
print(bsh("cat > /tmp/_lay.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_lay.lua 2>&1; rm -f /tmp/_lay.lua" % LUA, t=60))

print("\n== [4] live onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))

b.close()
print("\nDONE")

