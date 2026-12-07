"""Have Beryl (eco runtime) build the GL agent-scan VIE + full i1905 AP_AUTOCONFIGURATION_SEARCH
frame for each beacon, print OUI/TLV_TYPE constants + the exact frame bytes to send from the PC."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;/usr/lib/lua/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(mod) local o,r=pcall(require,mod); return o and r or nil end
local i1905=req('gl.mesh.i1905'); local onbd=req('gl.mesh.onbd')
local utils=req('gl.mesh.utils'); local uv=req('gl.mesh.utils-vendor')
io.write("MODULES i1905="..tostring(i1905~=nil).." onbd="..tostring(onbd~=nil).." utils="..tostring(utils~=nil).."\n")

-- i1905 CMDU types + TLV types
for _,n in ipairs({'CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH','CMDU_TYPE_AP_AUTOCONFIGURATION_RESPONSE',
  'CMDU_TYPE_AP_AUTOCONFIGURATION_WSC','TLV_TYPE_VENDOR_SPECIFIC','TLV_TYPE_MAC_ADDRESS_TYPE',
  'TLV_TYPE_AL_MAC_ADDRESS_TYPE','TLV_TYPE_SEARCHED_ROLE','TLV_TYPE_AUTOCONFIG_FREQ_BAND',
  'TLV_TYPE_END_OF_MESSAGE'}) do
  if i1905 and i1905[n]~=nil then io.write("i1905."..n.." = "..tostring(i1905[n]).."\n") end
end

-- GL OUI in hex
local function hexb(s) if type(s)~='string' then return tostring(s) end
  local t={} for i=1,#s do t[#t+1]=string.format("%02x",s:byte(i)) end return table.concat(t," ") end
if utils and utils.get_gl_mesh_oui then
  local o=utils.get_gl_mesh_oui()
  io.write("GL_MESH_OUI = "..hexb(o).." (len "..tostring(type(o)=='string' and #o or -1)..")\n")
end
if uv and uv.GL_MESH_OUI_BIN then io.write("GL_MESH_OUI_BIN = "..hexb(uv.GL_MESH_OUI_BIN).."\n") end

-- x25519 keygen
local crypt=req('gl.mesh.crypt')
local PKEY1,PKEY5
if crypt and crypt.gen_x25519_key then
  local o1,pub1,priv1=pcall(crypt.gen_x25519_key)
  local o5,pub5,priv5=pcall(crypt.gen_x25519_key)
  if o1 then PKEY1=pub1 end
  if o5 then PKEY5=pub5 end
  io.write("x25519 193 pubkey="..(PKEY1 and hexb(PKEY1) or "ERR").."\n")
  io.write("x25519 195 pubkey="..(PKEY5 and hexb(PKEY5) or "ERR").."\n")
end

-- build agent-scan VIE for 193
local function build_vie(mac, pkey)
  local tries={
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {factory_mac=mac, pubkey=pkey}) end,
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {factory_mac=mac, pubkey=pkey, model="Beacon 2", name="nokia", hostname=mac}) end,
    function() return onbd.build_vie({oui_type=onbd.OUI_TYPE_AGENT_SCAN, attrs={factory_mac=mac, pubkey=pkey}}) end,
  }
  for i,f in ipairs(tries) do
    local ok,v=pcall(f)
    if ok and v then io.write("VIE build try"..i.." OK len="..tostring(#tostring(v)).." hex="..hexb(tostring(v)).."\n") return tostring(v) end
    io.write("VIE try"..i.." err "..tostring(v).."\n")
  end
end
local V1=build_vie("MAC_17", PKEY1)
local V5=build_vie("MAC_24", PKEY5)

-- assemble full frames: reuse Beryl's captured 893a i1905 template shape if available
io.write("HAS_VIE_193="..tostring(V1~=nil).." HAS_VIE_195="..tostring(V5~=nil).."\n")
io.write("PROBE_DONE\n")
"""
b = BerylSSH()
def heredoc(lua, remote):
    return "cat > %s <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco %s 2>&1; rm -f %s" % (remote, lua, remote, remote)
rc, out, err = b.run(heredoc(LUA, "/tmp/_vb3.lua"), timeout=90)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:300])
b.close()
print("DONE")

