"""Safety + ground-truth + byte-exact framing for the candidate(25)->key-negotiation(10) sequence.
 [1] SAFETY: are the beacons blocked now? (PRECONFIG_BLOCKED / AGENT_AUTH_FAIL / blacklist state)
 [2] Ground truth: is 'cntr has no pubkey' still logging since last gl-mesh restart (i.e. no keypair yet)?
 [3] Byte-exact: call the module's OWN builders for the two onboarding VIEs the controller expects
     - candidate-online: what attrs does onbd_relay expect? (introspect onbd_relay's arg usage)
     - key-negotiation: build via the module, dump exact bytes
 [4] Confirm i1905d RX'd my msg-25 frames (did they actually arrive, or just log-dispatch)
"""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] SAFETY: blocked state of the beacons ==")
print(bsh("echo '--- mesh_node ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; "
          "echo '--- recent PRECONFIG_BLOCKED / AUTH_FAIL / block lines ---'; "
          "grep -aiE 'PRECONFIG_BLOCKED|AUTH_FAIL|auth fail|blocked|block_factory|AGENT_AUTH' /var/log/gl-mesh /tmp/log/gl-mesh.* 2>/dev/null | tail -12; "
          "echo '--- onbd.lua DATA_TYPE_PRECONFIG_BLOCKED value ---'; "
          "/usr/bin/eco -e \"local o=require 'gl.mesh.onbd' print('PRECONFIG_BLOCKED='..o.DATA_TYPE_PRECONFIG_BLOCKED)\" 2>&1", t=50))

print("== [2] ground truth: keypair still absent? ==")
print(bsh("echo '--- cntr-has-no-pubkey since file start ---'; grep -ac 'cntr has no pubkey' /var/log/gl-mesh; "
          "echo '--- last 3 such lines with timestamps ---'; grep -an 'cntr has no pubkey' /var/log/gl-mesh | tail -3; "
          "echo '--- any line showing the controller GOT a pubkey / started ECDH / shared_key set ---'; "
          "grep -aniE 'shared_key|pubkey set|keypair|cntr.*pubkey|ECDH|x25519' /var/log/gl-mesh | tail -8; "
          "echo '--- current gl-mesh pid + start (to scope 'since last restart') ---'; pidof gl-mesh", t=40))

print("== [3] byte-exact module builders ==")
BUILD = r"""
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local utils = require 'gl.mesh.utils'
local OUI = utils.get_gl_mesh_oui()
local function hx(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local fmac='ac8fa9fa8261'
local mac='MAC_17'
local SALT='0123456789abcdef'
local proof=onbd.calc_proof('6485', fmac, SALT)

print('-- OUI (real) = '..hx(OUI))
print('-- OUI_TYPE values: AGENT_SCAN='..onbd.OUI_TYPE_AGENT_SCAN..' AGEN_AUTH='..onbd.OUI_TYPE_AGEN_AUTH..' CNTR_PUBKEY='..onbd.OUI_TYPE_CNTR_PUBKEY..' CNTR_BH='..onbd.OUI_TYPE_CNTR_BH)
print('-- DATA_TYPE: FACTORY_MAC='..onbd.DATA_TYPE_FACTORY_MAC..' SALT='..onbd.DATA_TYPE_SALT..' PROOF='..onbd.DATA_TYPE_PROOF..' PUBKEY='..onbd.DATA_TYPE_PUBKEY..' MODEL='..onbd.DATA_TYPE_MODEL)

-- candidate-online attrs: mirror what a joiner would present (fmac + model + name + pubkey)
local attrs_c = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
             .. string.char(onbd.DATA_TYPE_PUBKEY) .. (onbd.calc_proof and (function() local okk,kk=pcall(require('gl.mesh.crypt').gen_x25519_key); return kk end)() or '')
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
local okcv, vie_c, ec = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs_c)
print('candidate build_vie ok='..tostring(okcv)..' len='..tostring(vie_c and #vie_c or 0)..' err='..tostring(ec))
if okcv then print('candidate vie hex = '..hx(vie_c)) end

-- key-negotiation / AGEN_AUTH attrs (fmac + salt + proof + model)
local attrs_k = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
             .. string.char(onbd.DATA_TYPE_SALT) .. SALT
             .. string.char(onbd.DATA_TYPE_PROOF) .. proof
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
local okkv, vie_k, ek = pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs_k)
print('keyneg build_vie ok='..tostring(okkv)..' len='..tostring(vie_k and #vie_k or 0)..' err='..tostring(ek))
if okkv then print('keyneg vie hex = '..hx(vie_k)) end

-- full VENDOR_SPECIFIC i1905 frame for each, byte-exact, using the module's i1905 wrap
local function frame(tag, oui_type, vie, mtype)
  local content = OUI .. string.pack('>I4', mtype or oui_type) .. vie
  local c = i1905.cmdu_new(i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0x8500)
  c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fmac) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
  local okp, pkt = pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then print(tag..' L2='..#pkt..' = '..hx(pkt)) end
end
if okcv then frame('CAND_I4=', onbd.OUI_TYPE_AGENT_SCAN, vie_c) end
if okkv then frame('KN_I4=',  onbd.OUI_TYPE_AGEN_AUTH, vie_k) end
print('BUILD_DONE')
"""
rc,out,err=b.run("cat > /tmp/_bx.lua <<'BX'\n%s\nBX\n/usr/bin/eco /tmp/_bx.lua 2>&1; rm -f /tmp/_bx.lua"%BUILD,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [4] did i1905d actually RX the msg-25 frames? ==")
print(bsh("grep -ah 'RX src: ac:8f\\|RX src: e0:1f' /var/log/i1905d.log 2>/dev/null | tail -8", t=30))
b.close()
print("DONE")

