"""Close the last two walls:
[1] gl_ie module: find its require name from onbd/onbd_controller string pools, load under eco,
    gl_ie.decode(build_vie output) -> parse_agent_scan_vie -> does it return the candidate table?
[2] direct-candidate whitelist: append both beacon MACs to /proc/gl-black_white_list/mesh_node, verify.
[3] check the last scan verdict (did the 20:40 scan finish? what did it say)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=90):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [0] last scan verdict (20:40 window) ==")
print(bsh("grep -ahE 'onboarding scan (started|finished)' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -4; "
          "grep -aE 'PRECONFIG|adding agent|add nodes|agent scan|vie|candidat' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -8"))

print("== [1] gl_ie module require name ==")
print(bsh("for f in onbd onbd_controller onbd_agent tlv utils; do "
          "echo \"--- $f ---\"; grep -aoE 'gl\\.mesh\\.[a-z_-]+|gl\\.ie|gl_ie[a-z_]*' /usr/local/lib/lua/5.4/gl/mesh/$f.lua 2>/dev/null | sort -u | head -8; done; "
          "echo '--- files: ---'; ls /usr/local/lib/lua/5.4/gl/mesh/ | grep -iE 'ie|tlv'"))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require,m) return o and r or nil end
local onbd = req('gl.mesh.onbd'); local crypt = req('gl.mesh.crypt'); local utils = req('gl.mesh.utils')
local DFM, DP, DM = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

local candidates = {}
for _, nm in ipairs({'gl.mesh.gl_ie','gl.mesh.gl-ie','gl.ie','gl.mesh.ie','gl.mesh.tlv','gl.mesh.utils-vendor','gl.mesh.i1905c'}) do
  local m = req(nm); candidates[nm] = m
  if m then print(nm..' LOADED; keys: '..(function() local ks={} for k in pairs(m) do ks[#ks+1]=k end return table.concat(ks,',') end)()) end
end

local fk, pk = macb('MAC_17'), crypt.gen_x25519_key()
local attrs = string.char(DFM)..fk..string.char(DP)..pk..string.char(DM)..'Beacon 2'
local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
print('vie='..(ok and (function() local t={} for i=1,#vie do t[#t+1]=string.format('%02x',vie:byte(i)) end return table.concat(t) end)() or 'FAIL'))

for nm, m in pairs(candidates) do
  if m and m.decode then
    local o2, dec = pcall(m.decode, vie)
    print(string.format('%s.decode(vie) -> %s', nm, o2 and ('type='..type(dec)) or ('ERR '..tostring(dec):sub(1,60))))
    if o2 then
      local o3, res = pcall(onbd.parse_agent_scan_vie, dec)
      if o3 and type(res)=='table' then
        local ks={} for k in pairs(res) do ks[#ks+1]=k end
        print('  ** PARSE OK keys={'..table.concat(ks,',')..'} fmac='..tostring(res.factory_mac))
      else
        print('  parse(dec) -> '..(o3 and tostring(res):sub(1,40) or 'ERR '..tostring(res):sub(1,60)))
      end
    end
  end
  if m and m.gl_ie then
    local gie = m.gl_ie
    local o2, dec = pcall(function() return gie.decode(vie) end)
    if o2 then
      local o3, res = pcall(onbd.parse_agent_scan_vie, dec)
      print(string.format('%s.gl_ie.decode -> %s', nm, o3 and (type(res)=='table' and ('TABLE fmac='..tostring(res.factory_mac)) or 'nil') or 'ERR'))
    end
  end
end
print('GLIE_DONE')
"""
out = bsh("cat > /tmp/_gie.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_gie.lua 2>&1; rm -f /tmp/_gie.lua" % LUA)
print(out if out.strip() else "(empty)")

print("== [2] direct-candidate whitelist: append beacons to mesh_node ==")
out = bsh("echo 'before:'; cat /proc/gl-black_white_list/mesh_node; "
          "echo 'MAC_17' >> /proc/gl-black_white_list/mesh_node 2>&1; echo 'append1 rc='$?; "
          "echo 'MAC_24' >> /proc/gl-black_white_list/mesh_node 2>&1; echo 'append2 rc='$?; "
          "sleep 1; echo 'after:'; cat /proc/gl-black_white_list/mesh_node")
print(out)

print("== [2b] sync_mesh_node_list / apply: does uci need a commit? (try uci add + sync via gl-mesh) ==")
out = bsh("ubus call gl-mesh refresh_onbd_code '{}' 2>&1 | head -2; "
          "ubus list | grep -iE 'mesh|onbd' ; "
          "echo '--- mesh_node after ---'; cat /proc/gl-black_white_list/mesh_node")
print(out if out.strip() else "(empty)")

b.close()
print("DONE")

