import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=90):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] which modules define/use gl_ie (require names) ==")
print(bsh("grep -raoE \"require\\('[^']*ie[^']*'\\)|require\\('[^']*tlv[^']*'\\)\" /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | sort -u | head -10; "
          "echo '--- files named ie/tlv ---'; ls /usr/local/lib/lua/5.4/gl/mesh/ | grep -iE 'ie|tlv'"))

print("== [2] strings in onbd.lua around parse_agent_scan_vie (field reads) ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | grep -aE 'parse_agent_scan_vie|factory_mac|OUI|gl_ie|decode|byte|sub|pack|DATA_TYPE' | head -25"))

print("== [3] onbd_agent: how the REAL agent builds its scan vie ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd_agent.lua 2>/dev/null | grep -aE 'agent scan|build_vie|OUI_TYPE_AGENT_SCAN|scan_vie|DATA_TYPE|add_scan|factory_mac|pubkey|model' | head -30"))

print("== [4] try gl_ie under its real name + decode round-trip on Beryl ==")
LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require,m) return o and r or nil end
local onbd = req('gl.mesh.onbd'); local crypt = req('gl.mesh.crypt'); local utils = req('gl.mesh.utils')
local DFM, DP = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end
-- guess candidate module names
for _, nm in ipairs({'gl.mesh.ie','gl.mesh.tlv','gl.mesh.gl-ie','eco.gl-mesh.ie','gl.mesh.utils-vendor'}) do
  local m = req(nm)
  print(nm..' loaded='..tostring(m~=nil))
  if m and m.decode then print('  has decode') end
end
-- the OUI wrapper byte 'dd' = 0xdd? check onbd for OUI_TYPE values + what byte 1 of vie means
print('OUI bytes:', (function() local t={} for i=1,#utils.get_gl_mesh_oui() do t[#t+1]=string.format('%02x', utils.get_gl_mesh_oui():byte(i)) end return table.concat(t) end)())
-- try: maybe parse wants vie WITHOUT the model, or WITH model but pubkey before model... dump parse via a trace
local fk = macb('MAC_17'); local pk = crypt.gen_x25519_key()
-- brute: every combination of {fm, pk, model} orderings
local combos = {
  {DFM,DP},
  {DP,DFM},
}
local i=1
for _, order in ipairs(combos) do
  for _, withmodel in ipairs({false,true}) do
    local attrs = ''
    for _, ty in ipairs(order) do
      if ty==DFM then attrs = attrs .. string.char(DFM) .. fk else attrs = attrs .. string.char(DP) .. pk end
    end
    if withmodel then attrs = attrs .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2' end
    local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
    if ok then
      -- try parse on OUI+type+attrs (no dd wrapper)
      local gl_ie = utils.get_gl_mesh_oui() .. string.char(onbd.OUI_TYPE_AGENT_SCAN) .. attrs
      local o2, r = pcall(onbd.parse_agent_scan_vie, gl_ie)
      print(string.format('combo%s model=%s parse(gl_ie) -> %s', i, tostring(withmodel), (o2 and (type(r)=='table' and ('TABLE fmac='..tostring(r.factory_mac)) or 'nil') or tostring(r):sub(1,40))))
    end
    i=i+1
  end
end
print('COMBO_DONE')
"""
rc, out, err = b.run("cat > /tmp/_ie.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ie.lua 2>&1; rm -f /tmp/_ie.lua" % LUA, timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err[:300])
b.close()
print("DONE")

