"""Have Beryl build the exact SEARCH CMDUs (its own modules), print full L2 frame hex for PC to fire.
Tries build_vie signatures with STRING data (not tables), assembles i1905 CMDU via cmdu_new + add_tlv,
packs, and dumps frames + VIEs to /tmp/_frames193.hex etc."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;/usr/lib/lua/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(mod) local o,r=pcall(require,mod); return o and r or nil end
local i1905=req('gl.mesh.i1905'); local onbd=req('gl.mesh.onbd'); local utils=req('gl.mesh.utils')
local crypt=req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return tostring(s) end
  local t={} for i=1,#s do t[#t+1]=string.format("%02x",s:byte(i)) end return table.concat(t) end

local OUI = utils.get_gl_mesh_oui()
io.write("OUI="..hexb(OUI).." TLV_VENDOR="..tostring(i1905.TLV_TYPE_VENDOR_SPECIFIC).." SEARCH="..tostring(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH).."\n")

local function pkey_for(seed)
  local o,p = pcall(crypt.gen_x25519_key)
  if o then return p end
  return string.rep("\x11", 32)
end

-- find a working build_vie call for one attr: build_vie(oit, dtype, data_str)
local function build_one(oit, dtype, data, tag)
  local tries = {
    function() return onbd.build_vie(oit, dtype, data) end,
    function() return onbd.build_vie(oit, {data}) end,
    function() return onbd.build_vie(oit, dtype, {data}) end,
    function() return onbd.build_pubkey_vie_hex(oit, data) end,
  }
  for i,f in ipairs(tries) do
    local ok,v = pcall(f)
    if ok and type(v)=='string' then io.write(tag.." try"..i.." VIE("..(#v).."B) = "..hexb(v).."\n") return v end
    io.write(tag.." try"..i.." err "..tostring(v):sub(1,90).."  ")
  end
  return nil
end

-- factory_mac as raw 6 bytes (DATA_TYPE_FACTORY_MAC) and pubkey raw 32B
local BEACONS = {
  {tag="193", mac="MAC_17"},
  {tag="195", mac="MAC_24"},
}
local function fmac_bytes(m) local t={} for p in m:gmatch("..") do t[#t+1]=tonumber(p,16) end
  return string.char(table.unpack(t)) end

for _,B in ipairs(BEACONS) do
  local fk = fmac_bytes(B.mac)
  local pk = pkey_for(B.tag)
  local v1 = build_one(onbd.OUI_TYPE_AGENT_SCAN, onbd.DATA_TYPE_FACTORY_MAC, fk, B.tag..".fmac")
  local v2 = build_one(onbd.OUI_TYPE_AGENT_SCAN, onbd.DATA_TYPE_PUBKEY, pk, B.tag..".pubkey")
  if v1 and v2 then
    local vie = v1 .. v2
    io.write(B.tag.." AGENT_SCAN_VIE("..#vie.."B) = "..hexb(vie).."\n")
    -- assemble the i1905 SEARCH CMDU: VENDOR_SPECIFIC TLV carrying OUI + VIE
    local content = OUI .. vie
    local c = i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0)
    if type(c)~='table' then io.write(B.tag.." cmdu_new failed: "..tostring(c).."\n")
    else
      c:set_src(B.mac); c:set_dest("MAC_03")
      local o3,o4 = pcall(function() c:set_fid(0) end)
      local o5,o5r = pcall(function() c:set_last_fragment(true) end)
      local o6 = pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
      if not o6 then io.write(B.tag.." add_tlv err "..tostring(o5r)..", trying add_tlv with plain\n") end
      local okp, pkt = pcall(c.pack)
      if okp and type(pkt)=='string' then
        io.write(B.tag.." SEARCH_FRAME("..#pkt.."B) = "..hexb(pkt).."\n")
        local f = string.format("/tmp/_frame%s.hex", B.tag)
        local fh = io.open(f, "w"); fh:write(hexb(pkt) or ""); fh:close()
        io.write(B.tag.." saved to "..f.."\n")
      else
        io.write(B.tag.." pack err "..tostring(pkt).."\n")
      end
    end
  else
    io.write(B.tag.." VIE build failed, skipping frame\n")
  end
end
io.write("BUILDER_DONE\n")
"""
b = BerylSSH()
rc, out, err = b.run(
    "cat > /tmp/_fb.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_fb.lua 2>&1; rm -f /tmp/_fb.lua" % LUA,
    timeout=90)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:300])
# read back the frame files
rc, out, err = b.run("ls -la /tmp/_frame*.hex 2>/dev/null; echo ---; cat /tmp/_frame193.hex 2>/dev/null; echo; echo ---; cat /tmp/_frame195.hex 2>/dev/null", timeout=30)
print(out if out.strip() else "(no frame files)")
b.close()
print("DONE")

