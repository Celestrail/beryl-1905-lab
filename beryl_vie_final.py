"""Get the EXACT agent-scan VIE bytes from Beryl's onbd.build_vie (attrs keyed by DATA_TYPE),
round-trip verify with parse_agent_scan_vie, and print VIE hex for PC-side i1905 SEARCH assembly."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;/usr/lib/lua/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r=pcall(require,m); return o and r or nil end
local i1905=req('gl.mesh.i1905'); local onbd=req('gl.mesh.onbd'); local utils=req('gl.mesh.utils'); local crypt=req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return tostring(s) end local t={} for i=1,#s do t[#t+1]=string.format("%02x",s:byte(i)) end return table.concat(t) end

local OUI = utils.get_gl_mesh_oui()
io.write("OUI="..hexb(OUI).." SCAN="..tostring(onbd.OUI_TYPE_AGENT_SCAN).." DT_FMAC="..tostring(onbd.DATA_TYPE_FACTORY_MAC).." DT_PKEY="..tostring(onbd.DATA_TYPE_PUBKEY).."\n")

local function fmac(m) local t={} for p in m:gmatch("..") do t[#t+1]=tonumber(p,16) end return string.char(table.unpack(t)) end
local function pkey() local o,p=pcall(crypt.gen_x25519_key); return (o and p) or string.rep("\x11",32) end

-- build_vie with attrs table keyed by DATA_TYPE
local function build(tag, mac)
  local fk = fmac(mac); local pk = pkey()
  io.write(tag.." fmac="..hexb(fk).." pkey(8)="..pk:sub(1,8).."\n")
  local cand = {
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {[onbd.DATA_TYPE_FACTORY_MAC]=fk, [onbd.DATA_TYPE_PUBKEY]=pk}) end,
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {[onbd.DATA_TYPE_FACTORY_MAC]=fk, [onbd.DATA_TYPE_PUBKEY]=pk, [onbd.DATA_TYPE_MODEL]="Beacon 2", [onbd.DATA_TYPE_NAME]="nokia", [onbd.DATA_TYPE_HOSTNAME]=mac}) end,
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {[onbd.DATA_TYPE_FACTORY_MAC]=fk, [onbd.DATA_TYPE_PUBKEY]=pk}, OUI) end,
  }
  for i,f in ipairs(cand) do
    local ok,v = pcall(f)
    if ok and type(v)=='string' then
      io.write(tag.." VIE try"..i.." OK ("..#v.."B) = "..hexb(v).."\n")
      -- round-trip: does parse_agent_scan_vie accept it?
      local okp, r = pcall(function() return onbd.parse_agent_scan_vie(v, "0.0.0.0", onbd.OUI_TYPE_AGENT_SCAN) end)
      io.write(tag.." parse round-trip: "..(okp and "ACCEPTED" or ("rejected: "..tostring(r))).."\n")
      return v
    end
    io.write(tag.." try"..i.." err "..tostring(v):sub(1,90).."\n")
  end
  return nil
end
local V1 = build("193","MAC_17")
local V5 = build("195","MAC_24")
io.write("HAS_V1="..tostring(V1~nil).." HAS_V5="..tostring(V5~nil).."\n")
-- also show whether build_vie output already includes OUI prefix
if V1 then io.write("V1 starts_with_OUI="..tostring(V1:sub(1,3)==OUI).."\n") end
io.write("BUILDER_DONE\n")
"""
b = BerylSSH()
rc, out, err = b.run("cat > /tmp/_fb.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_fb.lua 2>&1; rm -f /tmp/_fb.lua" % LUA, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:300])
b.close()
print("DONE")

