"""Read-only: nail the code-join proof construction.
[1] extract controller CNTR_PUBKEY VIE (pubkey+salt) from the broadcast template
[2] list gl.mesh.crypt API + the pre-generated beacon keypairs
[3] probe calc_proof arg orderings (32B HMAC-SHA256 keyed by shared_key)
[4] dump agent-side proof construction strings (key order / code involvement)
NO frame firing this pass."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import json

# local template (Beryl's own 387B broadcast) -> source of its CNTR_PUBKEY VIE
d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
TPL = TEMPLATE.hex()

b = BerylSSH()
def bsh(cmd, t=50):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local crypt = require 'gl.mesh.crypt'
local i1905 = require 'gl.mesh.i1905'
local utils = require 'gl.mesh.utils'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local GL_OUI = utils.get_gl_mesh_oui()
print('GL_OUI=' .. hexb(GL_OUI))

print('== crypt API ==')
local cn=0 for k,v in pairs(crypt) do if type(v)=='function' then cn=cn+1 print('  fn '..k) end end
print('crypt fn count=' .. cn)

-- read pre-generated beacon keypairs
local f=io.open('/tmp/_priv193.hex','r'); local pv13 = f and f:read('*a') or ''; if f then f:close() end
local f=io.open('/tmp/_priv195.hex','r'); local pv15 = f and f:read('*a') or ''; if f then f:close() end
print('priv193=' .. (pv13 ~= '' and hexb(pv13) or '(missing)'))
print('priv195=' .. (pv15 ~= '' and hexb(pv15) or '(missing)'))

-- regenerate if missing, so we always have a usable beacon keypair
local pv, pub
if pv13 == '' then
  local o, pr, pk = pcall(crypt.gen_x25519_key)
  pv, pub = (o and pr or ''), (o and pk or '')
  print('generated pv=' .. hexb(pv) .. ' pub=' .. hexb(pub))
else
  pv = pv13
end

print('== parse broadcast CNTR_PUBKEY VIE from template ==')
local tpl = ('%s'):format():sub(1,0)
local raw = ('%s'):format(TEMPLATE_HEX):gsub('%x%x', function(cc) return string.char(tonumber(cc,16)) end)
-- i1905 TLV parse: after 4-byte header (type+mid? ) GL uses cmdu_from; but our template is a full frame.
-- Simplest: use i1905.cmdu_from on the L4 payload. L2 = 4(dst)+4(src)+... template layout from notes:
-- [L2 dst 6][L2 src 6][etype 2][xx 2][type 2][mid 2][fid 1][flag 1][TLVs...]
-- i1905 payload starts at byte offset 22 (after L2+etype+prefix), or use etype framing.
local l4 = raw:sub(22)   -- after 14 L2 + 2 etype + 2 prefix
local ok, c = pcall(i1905.cmdu_from, l4)
print('cmdu_from ok=' .. tostring(ok) .. ' type=' .. (ok and tostring(c and c:get_type()) or tostring(c)))
if ok and c then
  local found=false
  for tlv in c:tlvs() do
    local ty = tlv:get_type and tlv:get_type() or (tlv:type and tlv:type())
    if ty == i1905.TLV_TYPE_VENDOR_SPECIFIC then
      local body = tlv:get_data and tlv:get_data() or (tlv:data and tlv:data())
      if body and #body > 4 and body:sub(1,3) == GL_OUI then
        local vtype = body:sub(4,4):byte()
        print('  VIE OUI_TYPE=' .. vtype .. ' (CNTR_PUBKEY=' .. onbd.OUI_TYPE_CNTR_PUBKEY .. ') len=' .. #body)
        if vtype == onbd.OUI_TYPE_CNTR_PUBKEY then
          -- attrs: PUBKEY(1)=32B, SALT(2)=?B
          local p = 5
          local attrs = body:sub(5)
          local dp = onbd.DATA_TYPE_PUBKEY, ds = onbd.DATA_TYPE_SALT
          while #attrs > 0 do
            local at = attrs:sub(1,1):byte(); attrs = attrs:sub(2)
            if at == dp or at == ds then
              local val = attrs:sub(1,32)
              print('   DATA_TYPE_' .. (at==dp and 'PUBKEY' or 'SALT') .. '=' .. hexb(val))
              attrs = attrs:sub(33)
            end
          end
          found=true
        end
      end
    end
  end
  if not found then print('  (no CNTR_PUBKEY VIE found in template; will derive another way)') end
end
"""
LUA = LUA.replace("TEMPLATE_HEX", TPL)
print("== [onbd/crypt/template introspection] ==")
print(bsh("cat > /tmp/_pj.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_pj.lua 2>&1; rm -f /tmp/_pj.lua" % LUA, t=60))

print("\n== [4] agent-side proof construction (bytecode strings) ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd_agent.lua 2>/dev/null | grep -anE 'calc_proof|shared_key|hmac|sha256|proof|x25519_ecdh|gen_x25519|onbd_code|code|salt|pubkey|cntr_pubkey|agen_auth|OUI_TYPE_AGEN' | head -50"))

print("\n== [5] calc_proof arg-order probe (using test keys) ==")
LUA2 = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local crypt = require 'gl.mesh.crypt'
local hexb = function(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
-- controller pubkey+salt pulled from [onbd introspection] above? Use placeholder real values:
local CTR_PK = 'CTR_PK_HEX'      -- 64 hex
local CTR_SALT = 'CTR_SALT_HEX'   -- 64 hex
local o1, apv, apk = pcall(crypt.gen_x25519_key)
local agent_priv = o1 and apv or ''
local agent_pub  = o1 and apk or ''
print('agent_pub=' .. hexb(agent_pub))
local osk, skey = pcall(crypt.x25519_ecdh, agent_priv, ('%s'):format(CTR_PK):gsub('%x%x', function(c) return string.char(tonumber(c,16)) end))
print('shared_key ok=' .. tostring(osk) .. ' = ' .. (osk and hexb(skey) or tostring(skey)))
if osk and skey then
  local code = '4430'
  local saltb = (CTR_SALT:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end))
  -- candidate constructions
  local function show(label, r) print(label .. ' -> ' .. hexb(r)) end
  show('calc_proof(skey, code)',        onbd.calc_proof(skey, code))
  show('calc_proof(skey, saltb)',       onbd.calc_proof(skey, saltb))
  show('calc_proof(skey, code..saltb)', onbd.calc_proof(skey, code..saltb))
  show('calc_proof(skey, saltb..code)', onbd.calc_proof(skey, saltb..code))
end
"""
# Fill controller pubkey/salt placeholders once read from the [onbd] section; if missing, run a probe with a self-generated ctr key to confirm ORDER + LENGTH only.
print(bsh("cat > /tmp/_pj2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_pj2.lua 2>&1; rm -f /tmp/_pj2.lua" % LUA2, t=60))

b.close()
print("\nDONE")
