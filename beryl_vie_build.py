"""Build Beryl's OWN agent-scan VIE + full i1905 SEARCH frames (for 193 & 195) using Beryl's Lua modules.
Output: /tmp frames as hex lines -> PC just sendp()s them. Also dumps the OUI / OUI_TYPE / DATA_TYPE constants."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath

local function req(mod)
  local ok, r = pcall(require, mod)
  if ok then return r end
  io.write("REQFAIL "..mod..": "..tostring(r).."\n")
  return nil
end
local i1905 = req('gl.mesh.i1905')
local onbd  = req('gl.mesh.onbd')
local utils = req('gl.mesh.utils')
local uv    = req('gl.mesh.utils-vendor')

io.write("MODULES: i1905="..tostring(i1905~=nil).." onbd="..tostring(onbd~=nil).." utils="..tostring(utils~=nil).." utils-vendor="..tostring(uv~=nil).."\n")

-- 1) constants
local SRC = onbd or i1905
for m in pairs({onbd=onbd, i1905=i1905, uv=uv}) do
  local mod = m
  for _,n in ipairs({'OUI_TYPE_NONE','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_CNTR_BH','OUI_TYPE_AGEN_AUTH','OUI_TYPE_AGENT_SCAN',
   'DATA_TYPE_PUBKEY','DATA_TYPE_SALT','DATA_TYPE_PROOF','DATA_TYPE_CIPHER_TEXT','DATA_TYPE_MAC',
   'DATA_TYPE_FACTORY_MAC','DATA_TYPE_MODEL','DATA_TYPE_NAME','DATA_TYPE_HOSTNAME','DATA_TYPE_PRECONFIG_BLOCKED'}) do
    local v = mod[n]
    if v ~= nil then io.write(string.format("%s.%s = %s\n", n, tostring(mod), tostring(v))) end
  end
end
if uv and uv.GL_MESH_OUI_BIN then
  io.write("GL_MESH_OUI_BIN = ")
  for i=1,#uv.GL_MESH_OUI_BIN do io.write(string.format("%02x", uv.GL_MESH_OUI_BIN:byte(i))) end
  io.write("\n")
end
if utils and utils.get_gl_mesh_oui then
  local o = pcall(function() return utils.get_gl_mesh_oui() end)
  io.write("utils.get_gl_mesh_oui() = "..tostring(o).."\n")
end

-- 2) module key lists
for name, mod in pairs({onbd=onbd, i1905=i1905}) do
  if mod then
    local ks = {}
    for k,_ in pairs(mod) do ks[#ks+1]=k end
    table.sort(ks)
    io.write(name.." KEYS: "..table.concat(ks," ").."\n")
  end
end

-- 3) param names for the builders we need
local function sig(f, label)
  if type(f)~='function' then io.write(label..": NOT A FUNCTION ("..tostring(f)..")\n") return end
  local info = debug.getinfo(f,'u')
  local names = {}
  if info.nparams then for i=1,#info.nparams do names[i]=info.nparams[i] end end
  io.write(label.." params("..tostring(info.nparams or 0).."): "..table.concat(names," ").."\n")
end
if onbd then
  sig(onbd.build_vie, "onbd.build_vie")
  sig(onbd.build_vie_hex, "onbd.build_vie_hex")
  sig(onbd.build_pubkey_vie_hex, "onbd.build_pubkey_vie_hex")
  sig(onbd.parse_agent_scan_vie, "onbd.parse_agent_scan_vie")
end
if i1905 then
  sig(i1905.cmdu_new, "i1905.cmdu_new")
end

-- 4) try building the agent-scan VIE for one beacon (adapt to signature found)
if onbd and onbd.OUI_TYPE_AGENT_SCAN and onbd.DATA_TYPE_PUBKEY then
  local PKEY = ("\xff"):rep(1) .. ("\x2b"):rep(31)  -- placeholder; gen_x25519_key preferred
  local crypt = req('gl.mesh.crypt')
  if crypt and crypt.gen_x25519_key then
    local okp, p2, p3 = pcall(crypt.gen_x25519_key)
    if okp then PKEY = p2 end
    io.write("gen_x25519_key -> "..(okp and "OK" or tostring(p2)).."\n")
  end
  io.write("PKEY hex="..PKEY:lower():gsub("(.)(.)","%1%2 ").."\n")

  local MAC = "MAC_17"
  -- try plausible signatures
  local tries = {
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {factory_mac=MAC, pubkey=PKEY, model="Beacon 2", name="nokia", hostname="193"}) end,
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, MAC, PKEY) end,
    function() return onbd.build_vie({factory_mac=MAC, pubkey=PKEY}) end,
  }
  for i,f in ipairs(tries) do
    local okv, v = pcall(f)
    if okv and v ~= nil then
      io.write(string.format("BUILD_VIE try%d OK: %s\n", i, (type(v)=='string' and v:lower():match("^%x+$") and v or "len="..tostring(#tostring(v)))))
      break
    end
    io.write(string.format("BUILD_VIE try%d err: %s\n", i, tostring(v)))
  end
end
io.write("PROBE_DONE\n")
"""

b = BerylSSH()
def heredoc(lua, remote):
    return "cat > %s <<'AGNEOF'\n%s\nAGNEOF\nlua5.4 %s 2>&1; rc=$?; rm -f %s; exit $rc" % (remote, lua, remote, remote)
rc, out, err = b.run(heredoc(LUA, "/tmp/_vb.lua"), timeout=90)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:300])
b.close()
print("DONE")

