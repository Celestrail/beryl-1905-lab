"""Pass A v3: correct offsets. i1905 L4 = TEMPLATE[16:] (L2 14 + etype 2).
i1905 header = type(2)+mid(2)+fid(1)+flag(1) = 6 bytes, then TLVs.
Use i1905.cmdu_from as the parser of record; fallback to a manual walk.
Hex delivered via file (no inline-literal quoting bug). Read-only."""
import sys, os, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
# assert L2 etype
assert int.from_bytes(TEMPLATE[12:14],"big")==0x893A, "not an i1905 frame"
L4 = TEMPLATE[16:]          # start of i1905 payload (type at L4[0:2])
print("template len=%d | i1905 type=%s | L4 len=%d" % (len(TEMPLATE), L4[0:2].hex(), len(L4)))

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== write L4 to file ==")
print(bsh("cat > /tmp/_tpl_l4.hex <<'H'\n%s\nH\nwc -c /tmp/_tpl_l4.hex" % L4.hex(), t=30))

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local fh = io.open('/tmp/_tpl_l4.hex','r'); local hx = (fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hx:gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
print('L4 bytes=' .. #raw .. ' head=' .. hexb(raw):sub(1,32))
print('const CNTR_PUBKEY='..tostring(onbd.OUI_TYPE_CNTR_PUBKEY)
      ..' AGENT_SCAN='..tostring(onbd.OUI_TYPE_AGENT_SCAN)
      ..' AGEN_AUTH='..tostring(onbd.OUI_TYPE_AGEN_AUTH)
      ..' PUBKEY='..tostring(onbd.DATA_TYPE_PUBKEY)..' SALT='..tostring(onbd.DATA_TYPE_SALT)
      ..' PROOF='..tostring(onbd.DATA_TYPE_PROOF)..' FACTORY_MAC='..tostring(onbd.DATA_TYPE_FACTORY_MAC)
      ..' MODEL='..tostring(onbd.DATA_TYPE_MODEL))

-- authoritative parse
local ok, c = pcall(i1905.cmdu_from, raw)
print('cmdu_from ok=' .. tostring(ok) .. (ok and '' or (' err='..tostring(c))))

-- manual walk: header type(2)+mid(2)+fid(1)+flag(1), TLV type(1)+len(2 be)+val
if not ok then
  pcall(function()
    local ty = raw:byte(1,2); ty = ty or 0
    print(string.format('hdr type=%04x mid=%04x fid=%d flag=%d',
          raw:byte(1)*256+raw:byte(2), raw:byte(3)*256+raw:byte(4), raw:byte(5), raw:byte(6)))
    local p = 7
    while p + 3 <= #raw do
      local t = raw:byte(p); local ln = raw:byte(p+1)*256 + raw:byte(p+2)
      io.write(string.format('TLV type=%d (0x%02x) len=%d', t, t, ln))
      if t == 11 and ln > 3 then
        local val = raw:sub(p+3, p+2+ln)
        -- VIEs: OUI(3)+vtype(1)+vlen(1)+attrs(vlen)
        local vp = 1
        while vp + 5 <= #val do
          local oui = val:sub(vp, vp+3)
          local vt  = val:byte(vp+4)
          local vl  = val:byte(vp+5)
          local attrs = val:sub(vp+6, vp+5+vl)
          print(string.format('   VIE oui=%s type=%d (0x%02x) len=%d attrs_head=%s',
                hexb(oui), vt, vt, vl, hexb(attrs):sub(1,80)))
          if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
            local ap = 1
            while ap + 1 <= #attrs do
              local at = attrs:byte(ap); ap = ap+1
              if at == onbd.DATA_TYPE_PUBKEY then print('      CNTR_PUBKEY='..hexb(attrs:sub(ap,ap+31))) ap=ap+32
              elseif at == onbd.DATA_TYPE_SALT then print('      CNTR_SALT  ='..hexb(attrs:sub(ap,ap+31))) ap=ap+32
              else print('      (attr type '..at..' skipped)'); break end
            end
          end
          vp = vp + 6 + vl
          if vp > #val then break end
        end
      end
      p = p + 3 + ln
      if p > #raw then break end
    end
  end)
end
"""
print("\n== VIE walk (cmdu_from + manual) ==")
print(bsh("cat > /tmp/_w3.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_w3.lua 2>&1; rm -f /tmp/_w3.lua" % LUA, t=60))

b.close()
print("\nDONE")
