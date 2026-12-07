"""SETTLE the code-join: (1) calibrate the ON-WIRE i1905 CNTR_PUBKEY VIE via
build_vie (not the WLAN form) so I can read raw CTR_PUB/SALT from my capture;
(2) read what cntr_handle_probe_event actually consumes (i1905/ethernet vs wifi).
Purely read-only; decides go/no-go for firmware. No frames."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

# stage the captured 0x0004 vendor value
L4 = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4, t=30)

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end

-- [1] calibrate the ON-WIRE i1905 CNTR_PUBKEY VIE with build_vie
local pk = ('%s'):rep(1):gsub('%s','')  -- placeholder replaced below
local PKR = string.rep('\x33', 32)      -- 32-byte raw pubkey
local SLR = string.rep('\x55', 32)      -- 32-byte raw salt
local attrs = string.char(onbd.DATA_TYPE_PUBKEY) .. PKR
          .. string.char(onbd.DATA_TYPE_SALT) .. SLR
local ov, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_CNTR_PUBKEY, attrs)
print('build_vie(i1905 CNTR_PUBKEY) ok=' .. tostring(ov))
print('onwire VIE len=' .. (ov and #vie or 'NA') .. ' full=' .. (ov and hexb(vie) or tostring(vie)))

-- [2] read the captured on-wire vendor value and locate the CNTR_PUBKEY VIE
local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
local p = 9; local vendor = nil
while p + 2 <= #raw do
  local ty = raw:byte(p); local ln = raw:byte(p+1)*256 + raw:byte(p+2)
  local val = raw:sub(p+3, p+2+ln)
  if ty == 11 then vendor = val end
  p = p + 3 + ln
  if p > #raw then break end
end
print('vendor len=' .. (vendor and #vendor or 'none'))
if vendor then
  print('vendor FULL=' .. hexb(vendor))
  -- the calibrated on-wire VIE tells us: OUI(3)+OUI_TYPE(1)+VIE_LEN(1)+attrs(VIE_LEN)
  -- slide: find OUI(9483c4) then OUI_TYPE==1 (CNTR_PUBKEY)
  local q = 1; local got = false
  while q + 4 <= #vendor do
    if vendor:sub(q, q+2) == '\x94\x83' then
      local otype = vendor:byte(q+3)
      local vlen  = vendor:byte(q+4)
      local attrs = vendor:sub(q+5, q+4+vlen)
      io.write(string.format('VIE@%d OUI_TYPE=%d VLEN=%d attrs_head=%s', q-1, otype, vlen, hexb(attrs):sub(1,20)))
      if otype == onbd.OUI_TYPE_CNTR_PUBKEY then
        -- attrs = DATA_TYPE_PUBKEY(1)+pk(32)+DATA_TYPE_SALT(1)+salt(32)
        local ap = 1
        while ap + 1 <= #attrs do
          local at = attrs:byte(ap); ap = ap + 1
          if at == onbd.DATA_TYPE_PUBKEY then
            print('   CTR_PUB=' .. hexb(attrs:sub(ap, ap+31)))
            io.open('/tmp/_ctr_pk.hex','w'):write(hexb(attrs:sub(ap,ap+31))); ap = ap + 32; got = true
          elseif at == onbd.DATA_TYPE_SALT then
            print('   CTR_SALT=' .. hexb(attrs:sub(ap, ap+31)))
            io.open('/tmp/_ctr_salt.hex','w'):write(hexb(attrs:sub(ap,ap+31))); ap = ap + 32; got = true
          else print('   (attr ' .. at .. ')'); break end
        end
      end
      print()
      q = q + 5 + vlen
      if q > #vendor then break end
    else q = q + 1
    end
  end
  print('got_keypair=' .. tostring(got))
end
"""
print("== [1]+[2] on-wire keypair calibration + extract ==")
print(bsh("cat > /tmp/_k.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_k.lua 2>&1; rm -f /tmp/_k.lua" % LUA, t=60))
print("CTR_PUB :", bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip() or "(none)")
print("CTR_SALT:", bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip() or "(none)")

print("\n== [3] what does cntr_handle_probe_event consume? (transport) ==")
print("-- onbd_controller: probe / handle_probe / i1905 / wifi / nl80211 / probe_req strings --")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | grep -aniE 'probe|cntr_handle_probe|subscribe_probe|nl80211|WLAN|scan_wifi|iw |probe_req|assoc|on_wifi|X_PRPLWARE|amx|ubus' | sort -u | head -40"))
print("-- gl-mesh binary: probe subscription paths (amx/ubus object + method names) --")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aniE 'probe_req|handle_probe|X_PRPLWARE-COM|probe_event|AgentInfo|probe' | sort -u | head -25"))
print("-- how gl-mesh subscribes probe events (amx path from earlier logs) --")
print(bsh("grep -aE 'probe|X_PRPLWARE-COM_Agent|probe_req' /var/log/gl-mesh 2>/dev/null | tail -8"))

b.close()
print("\nDONE")
