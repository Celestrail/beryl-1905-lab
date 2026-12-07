"""Final introspection (read-only): KEY_NEGOTIATION handler arg convention + WPS-PBC RPC surface.
 [1] msg_handlers[10] battery with REAL i1905 cmdu objects (cmdu_from of a built msg-10 frame) +
     string gl_ie + plain vie -> which arg shape clears vendor.lua:536
 [2] same for msg_handlers[25] (candidate) to see what onbd_relay actually consumes
 [3] full gl-mesh ubus RPC sweep: every wps/pbc/pair/onbd method name (ubus list + targeted calls)
 [4] mesh-utils strings: the exact WPS-PBC trigger names (InitiateWPSPBC / call_wld_wps / wld API)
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

print("== [1]+[2] handler arg-convention battery with real cmdu objects ==")
BATT = r"""
local v = require 'gl.mesh.vendor'
local i1905 = require 'gl.mesh.i1905'
local onbd = require 'gl.mesh.onbd'
local utils = require 'gl.mesh.utils'
local OUI = utils.get_gl_mesh_oui()
local function hx(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE='6485'; local SALT='0123456789abcdef'; local fmac='ac8fa9fa8261'
local proof = onbd.calc_proof(CODE, fmac, SALT)
local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
            .. string.char(onbd.DATA_TYPE_SALT) .. SALT
            .. string.char(onbd.DATA_TYPE_PROOF) .. proof
            .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
local vie = onbd.build_vie(onbd.OUI_TYPE_AGEN_AUTH, attrs)
local content = OUI .. string.pack('>I4', 10) .. vie   -- I4=10 = MSG_TYPE_KEY_NEGOTIATION
-- build a real i1905 cmdu object
local c = i1905.cmdu_new(i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0x8600)
c:set_src('MAC_17'); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
local pkt = c:pack()
local okc, cmdu, ec = pcall(i1905.cmdu_from, pkt)
print('cmdu_from pkt ok='..tostring(okc)..' err='..tostring(ec))

local h10 = v.msg_handlers[10]
local h25 = v.msg_handlers[25]
local function try(label, f)
  local ok, r, e = pcall(f)
  print(('   %-38s -> ok=%s err=%s'):format(label, tostring(ok), tostring(e):gsub('\n.*',''):sub(1,90)))
end
print('-- handler[10] KEY_NEGOTIATION arg shapes --')
try('h10(cmdu, srcmac)',        function() return h10(cmdu, 'MAC_17') end)
try('h10(cmdu)',                function() return h10(cmdu) end)
try('h10(content, srcmac)',     function() return h10(content, 'MAC_17') end)
try('h10(vie, srcmac)',         function() return h10(vie, 'MAC_17') end)
try('h10(attrs, srcmac)',       function() return h10(attrs, 'MAC_17') end)
try('h10(cmdu:get_tlv(11),mac)',function() local t=pcall(cmdu.get_tlv, cmdu, 11); return h10(t and select(2,t) or content, 'MAC_17') end)
-- with a table wrapping
try('h10({gl_ie=content}, mac)',function() return h10({gl_ie=content, oui=OUI}, 'MAC_17') end)
try('h10({type=10, attrs=vie},m)',function() return h10({type=10, attrs=vie}, 'MAC_17') end)

print('-- handler[25] CANDIDATE arg shapes (did it read anything?) --')
try('h25(cmdu, srcmac)',  function() return h25(cmdu, 'MAC_17') end)
try('h25(content, srcmac)',function() return h25(content, 'MAC_17') end)
print('BATT_DONE')
"""
rc,out,err=b.run("cat > /tmp/_bt.lua <<'BT'\n%s\nBT\n/usr/bin/eco /tmp/_bt.lua 2>&1; rm -f /tmp/_bt.lua"%BATT,timeout=90)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [3] gl-mesh ubus method sweep ==")
print(bsh("ubus list 2>/dev/null | grep -aiE 'mesh|wps|onbd|gl'; echo '--- targeted ubus method calls ---'; "
          "for m in get_wps_status trigger_onbd_scan add_nodes set_onboard_code get_onbd_code "
          "initiate_wps_pbc start_wps_pbc wps_pbc_pbc call_wld_wps wld_wps wps_init wps_start start_pbc; do "
          "printf '%-22s: ' $m; ubus call gl-mesh $m 2>&1 | head -1; done", t=60))

print("== [4] mesh-utils WPS/PBC trigger strings ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua | grep -aiE 'wps|pbc|pair|onboard|wld|Initiate' | sort -u | head -40; "
          "echo '--- wld-vendor.lua ---'; strings /usr/local/lib/lua/5.4/gl/mesh/wld-vendor.lua 2>/dev/null | grep -aiE 'wps|pbc|pair|onboard|call_wld|Initiate' | sort -u | head -25; "
          "echo '--- vendor.lua wps/pbc ---'; strings /usr/local/lib/lua/5.4/gl/mesh/vendor.lua | grep -aiE 'wps|pbc|pair|onboard|Initiate' | sort -u | head -25", t=60))
b.close()
print("DONE")

