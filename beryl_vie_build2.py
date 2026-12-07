import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;/usr/lib/lua/?.lua;' .. package.path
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

io.write("MODULES: i1905="..tostring(i1905~=nil).." onbd="..tostring(onbd~=nil).." utils="..tostring(utils~=nil).." uv="..tostring(uv~=nil).."\n")

-- constants from whichever module defines them
local const_seen = {}
for mname, mod in pairs({i1905=i1905, onbd=onbd, utils=utils, uv=uv}) do
  if mod then
    for _,n in ipairs({'OUI_TYPE_NONE','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_CNTR_BH','OUI_TYPE_AGEN_AUTH','OUI_TYPE_AGENT_SCAN',
      'DATA_TYPE_PUBKEY','DATA_TYPE_SALT','DATA_TYPE_PROOF','DATA_TYPE_CIPHER_TEXT','DATA_TYPE_MAC',
      'DATA_TYPE_FACTORY_MAC','DATA_TYPE_MODEL','DATA_TYPE_NAME','DATA_TYPE_HOSTNAME','DATA_TYPE_PRECONFIG_BLOCKED'}) do
      local v = mod[n]
      if v ~= nil then
        local tag = mname.."."..n
        if not const_seen[tag] then
          io.write(string.format("%s = %s\n", tag, tostring(v)))
          const_seen[tag] = true
        end
      end
    end
  end
end
if uv then
  if uv.GL_MESH_OUI_BIN then
    io.write("GL_MESH_OUI_BIN=")
    for i=1,#uv.GL_MESH_OUI_BIN do io.write(string.format("%02x", uv.GL_MESH_OUI_BIN:byte(i))) end
    io.write("\n")
  end
  if uv.GL_MESH_OUI then io.write("GL_MESH_OUI="..tostring(uv.GL_MESH_OUI).."\n") end
end
if utils and utils.get_gl_mesh_oui then
  local ok, o = pcall(utils.get_gl_mesh_oui)
  io.write("utils.get_gl_mesh_oui() = "..(ok and tostring(o) or ("ERR "..tostring(o))).."\n")
end

-- function signatures
local function sig(mod, fn, label)
  if type(mod[fn])~='function' then io.write(label..": not a function\n") return end
  local info = debug.getinfo(mod[fn],'u')
  local names = {}
  for i=1,#(info.nparams or {}) do names[i]=info.nparams[i] end
  io.write(string.format("%s params: %s\n", label, table.concat(names," ")))
end
if onbd then
  sig(onbd,'build_vie','onbd.build_vie')
  sig(onbd,'build_vie_hex','onbd.build_vie_hex')
  sig(onbd,'build_pubkey_vie_hex','onbd.build_pubkey_vie_hex')
  sig(onbd,'parse_agent_scan_vie','onbd.parse_agent_scan_vie')
  sig(onbd,'gen_x25519_key','onbd.gen_x25519_key')
end
if i1905 then
  sig(i1905,'cmdu_new','i1905.cmdu_new')
end

-- attempt builds for 193 (MAC_17) and 195 (MAC_24)
local function try_build(mac, label)
  if not onbd or not onbd.OUI_TYPE_AGENT_SCAN then io.write(label..": SKIP (no onbd module)\n") return end
  local PKEY = ("\x01"):rep(32)
  local crypt = req('gl.mesh.crypt')
  if crypt and crypt.gen_x25519_key then
    local okp, pub, priv = pcall(crypt.gen_x25519_key)
    if okp and pub then PKEY = pub; io.write(label..": gen_x25519_key OK, pubkey(16hex)="..PKEY:sub(1,16).."\n") end
  end
  local tries = {
    function() return onbd.build_vie(onbd.OUI_TYPE_AGENT_SCAN, {factory_mac=mac, pubkey=PKEY}) end,
    function() return onbd.build_vie({oui_type=onbd.OUI_TYPE_AGENT_SCAN, attrs={factory_mac=mac, pubkey=PKEY}}) end,
    function() return onbd.build_vie_hex(onbd.OUI_TYPE_AGENT_SCAN, {factory_mac=mac, pubkey=PKEY}) end,
  }
  for i,f in ipairs(tries) do
    local okv, v = pcall(f)
    if okv and v ~= nil then
      local s = tostring(v)
      io.write(string.format("%s try%d OK (%d bytes): %.160s\n", label, i, #s, s))
      return
    else
      io.write(string.format("%s try%d err: %.120s\n", label, i, tostring(v)))
    end
  end
end
try_build("MAC_17", "193")
try_build("MAC_24", "195")
io.write("PROBE_DONE\n")
"""

b = BerylSSH()
def heredoc(lua, remote):
    return "cat > %s <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco %s 2>&1; rm -f %s" % (remote, lua, remote, remote)
rc, out, err = b.run(heredoc(LUA, "/tmp/_vb2.lua"), timeout=90)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:400])
b.close()
print("DONE")

