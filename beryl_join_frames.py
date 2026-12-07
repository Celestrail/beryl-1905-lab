"""Beryl builds the byte-exact i1905.1 AP_AUTOCONFIGURATION_SEARCH frames (via its own i1905 + onbd
modules under the eco runtime): VIE = build_vie(OUI_TYPE_AGENT_SCAN, attrs) where attrs is a STRING
(pack 'B' type-byte + raw value), i1905 CMDU carries TLV_VENDOR_SPECIFIC(OUI+VIE) + AL_MAC + SEARCHED_ROLE.
Emits full L2-frame hex (PC just sendp) + saves to /tmp/_fr_*.hex. Also dumps beryl's broadcast
CNTR_PUBKEY VIE so we can do the auth step later."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;/usr/lib/lua/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require, m) return o and r or nil end
local i1905 = req('gl.mesh.i1905'); local onbd = req('gl.mesh.onbd')
local utils = req('gl.mesh.utils'); local crypt = req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local function say(x) print(x) end

say("mods i1905="..tostring(i1905~=nil).." onbd="..tostring(onbd~=nil).." utils="..tostring(utils~=nil).." crypt="..tostring(crypt~=nil))
local OUI = utils.get_gl_mesh_oui()
say("OUI="..hexb(OUI))

local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

-- keys generated ON BERYL; privkeys kept in /tmp for the auth step
local pk13, pv13 = crypt.gen_x25519_key()
local pk15, pv15 = crypt.gen_x25519_key()
say("pk193="..hexb(pk13))
say("pk195="..hexb(pk15))
local f1 = io.open('/tmp/_priv193.hex','w'); f1:write(hexb(pv13)); f1:close()
local f5 = io.open('/tmp/_priv195.hex','w'); f5:write(hexb(pv15)); f5:close()

-- agent-scan VIE attrs (minimal required pair, per parse_agent_scan_vie: factory_mac + pubkey)
local DFM, DP, DM, DN = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL, onbd.DATA_TYPE_NAME
local function mk_vie(mac, pk, model)
  local fk = macb(mac)
  local attrs = string.pack('B', DFM) .. fk .. string.pack('B', DP) .. pk
  if model then attrs = attrs .. string.pack('B', DM) .. model end
  local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
  if not ok or type(vie)~='string' then
    say("build_vie failed: "..tostring(vie))
    -- fallback: hand-rolled OUI + type + len + attrs
    vie = OUI .. string.char(onbd.OUI_TYPE_AGENT_SCAN) .. string.char(#attrs) .. attrs
    say("using hand-rolled VIE")
  end
  local body = (vie:sub(1,3) == OUI) and vie or (OUI .. vie)
  return body, pk
end

local function make_frame(tag, mac, pk, model)
  local body, _ = mk_vie(mac, pk, model)
  local o1, c = pcall(i1905.cmdu_new, i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0xBEE0 + math.random(0, 4095))
  if not o1 or type(c)~='table' then
    say(tag..' cmdu_new failed: '..tostring(c)); return nil
  end
  pcall(function() c:set_src(mac) end)
  pcall(function() c:set_dest('MAC_03') end)
  pcall(function() c:set_fid(0) end)
  pcall(function() c:set_last_fragment(true) end)
  pcall(function() c:set_relay_mcast(true) end)
  -- i1905-standard TLVs: AL_MAC (the agent's own i1905 MAC) + SEARCHED_ROLE (AP_AGENT=0)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, macb(mac)) end)
  pcall(function() c:add_tlv_u8(i1905.TLV_TYPE_SEARCHED_ROLE, 0) end)
  -- GL vendor VIE
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, body) end)
  local okp, pkt = pcall(function() return c:pack() end)
  if not okp or type(pkt)~='string' then
    say(tag..' pack failed: '..tostring(pkt)); return nil
  end
  say(tag..' i1905len='..#pkt..' head='..hexb(pkt:sub(1,16)))
  say(tag..' FULLFRAME='..hexb(pkt))
  local fh = io.open('/tmp/_fr_'..tag..'.hex','w'); fh:write(hexb(pkt)); fh:close()
  return pkt
end

make_frame('193', 'MAC_17', pk13, 'Beacon 2')
make_frame('195', 'MAC_24', pk15, 'Beacon 2')

-- Beryl's own broadcast CNTR_PUBKEY VIE (its pubkey for the later ECDH step)
local okc, cpv = pcall(function() return onbd.cntr_get_pubkey and onbd.cntr_get_pubkey() end)
say("cntr_pubkey_fetch="..(okc and 'ok' or tostring(cpv)))
say("BUILDER_DONE")
"""
b = BerylSSH()
rc, out, err = b.run("cat > /tmp/_jf.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_jf.lua 2>&1; rm -f /tmp/_jf.lua" % LUA, timeout=120)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:400])
rc2, out2, _ = b.run("echo '--- frames on beryl:'; for f in /tmp/_fr_193.hex /tmp/_fr_195.hex; do echo \"$f = $(cat $f 2>/dev/null | head -c 80)...\"; done", timeout=30)
print(out2 if out2.strip() else "(no frames)")
b.close()
print("DONE")

