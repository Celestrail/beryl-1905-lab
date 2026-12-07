import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

# find the lua 5.4 binary Beryl actually uses (the .lua files are LuaT 5.4 chunks)
rc, out, _ = b.run(
    "ls -la /usr/bin/lua* /usr/local/bin/lua* /usr/local/lib/lua/5.4/ 2>/dev/null | head; "
    "echo '--- eco lua? ---'; which eco; file /usr/bin/eco 2>/dev/null | head -1; "
    "echo '--- try running a 5.4 chunk under candidate interpreters ---'; "
    "for L in /usr/bin/lua /usr/bin/lua5.4 /usr/local/bin/lua /usr/local/bin/lua5.4 /bin/lua; do "
    "[ -x \"$L\" ] && echo \"try $L\" && \"$L\" -e \"print('ok', _VERSION)\" 2>&1 | head -1; done",
    timeout=40)
print(out if out.strip() else "(empty)")
print()

# Once we know the interpreter, dump the exact constants from the compiled modules.
LUA = r"""
-- find a working 5.4 path
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function try(mod)
  local ok, r = pcall(require, mod)
  if ok then return r end
  return nil
end
local onbd = try('gl.mesh.onbd')
local uv   = try('gl.mesh.utils-vendor')
local utils= try('gl.mesh.utils')
if onbd then
  print("ONBD keys:")
  for k,v in pairs(onbd) do
    if type(v)=='number' or type(v)=='string' then
      local n=select(1)
    end
  end
  -- print the specific constants
  for _,n in ipairs({'OUI_TYPE_NONE','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_CNTR_BH','OUI_TYPE_AGEN_AUTH','OUI_TYPE_AGENT_SCAN',
                    'DATA_TYPE_PUBKEY','DATA_TYPE_SALT','DATA_TYPE_PROOF','DATA_TYPE_CIPHER_TEXT','DATA_TYPE_MAC',
                    'DATA_TYPE_SSID','DATA_TYPE_PSK','DATA_TYPE_ENCRYPTION','DATA_TYPE_MODEL','DATA_TYPE_FACTORY_MAC',
                    'DATA_TYPE_NAME','DATA_TYPE_HOSTNAME','DATA_TYPE_PRECONFIG_BLOCKED'}) do
    print("  "..n.." = "..tostring(onbd[n]))
  end
end
if uv then
  print("utils-vendor GL_MESH_OUI = "..tostring(uv.GL_MESH_OUI))
  print("utils-vendor GL_MESH_OUI_BIN bytes = "..(uv.GL_MESH_OUI_BIN and (uv.GL_MESH_OUI_BIN:gsub('(.)(.)(.)(.)(.)(.)', function(a,b2,c,d,e,f2) return a..b2 end)) or 'nil'))
  -- hex of OUI bin
  local o = uv.GL_MESH_OUI_BIN
  if o then for i=1,#o do io.write(string.format("%02x ", o:byte(i))) end; print() end
end
if utils and utils.get_gl_mesh_oui then
  local o=utils.get_gl_mesh_oui()
  print("utils.get_gl_mesh_oui() = "..tostring(o))
end
print("RUNTIME_OK")
"""
rc, out, err = b.run(
    "cat > /tmp/_k.lua <<'AGNEOF'\n%s\nAGNEOF\n" % LUA +
    "for L in /usr/bin/lua /usr/bin/lua5.4 /usr/local/bin/lua /usr/local/bin/lua5.4 /bin/lua; do "
    "[ -x \"$L\" ] && { echo \"== $L ==\"; \"$L\" /tmp/_k.lua 2>&1 | head -60; } ; done; rm -f /tmp/_k.lua",
    timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err[:300])
b.close()
print("DONE")
