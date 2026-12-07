"""GL vendor msg_handlers introspection + controlled candidate/key-negotiation wire sequence.
 [1] msg_handlers[25]/[10]: upvalue list + proxy-table ACCESS logging (exact payload fields read)
 [2] real-table pcall probes (what arg2/arg3 are)
 [3] WIRE: build I4=25 (PRECONFIG_CANDIDATE_ONLINE) frames for 193+195:
        attrs = FACTORY_MAC + MODEL + NAME + SALT + PROOF(code,fmac,salt)
     + I4=10 (KEY_NEGOTIATION) frames with same attrs
 [4] fire one controlled round each during a triggered scan; watch gl-mesh for
     '[PRECONFIG-CANDIDATE]', 'authorized', 'pending auth', 'add node', 'blocked', 'auth fail'
 [5] verdict: add_nodes clean-shape, wpslist status, mesh_node, onbd_code
"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, Raw, sendp

b = BerylSSH()
def bsh(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

def rpc(m,p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch=G.rpc("challenge",{"username":"root"})["result"]; cr=G.sha256_crypt(os.environ.get("GLPW","__GLPW__"),ch["salt"])
    sid=G.rpc("login",{"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r=G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])); return r.get("result", r.get("error"))

print("== [1] msg_handlers[25]/[10] introspection ==")
INTROSPECT = r"""
local v = require 'gl.mesh.vendor'
for _, mt in ipairs({25, 10}) do
  local h = v.msg_handlers[mt]
  print('-- handler msg ' .. mt .. ' type=' .. type(h))
  if type(h) ~= 'function' then
    print('   no function handler')
  else
    local i = 1
    local ups = {}
    while i <= 30 do
      local n = debug.getupvalue(h, i)
      if not n then break end
      table.insert(ups, n)
      i = i + 1
    end
    print('   upvalues: ' .. table.concat(ups, ','))
    local payload = { factory_mac='ac8fa9fa8261', mac='ac8fa9fa8261', src='MAC_17',
                      model='Beacon 2', name='193', code='0000', salt='0123456789abcdef',
                      proof='p', attrs = string.rep('a', 32) }
    local ok, r, e = pcall(h, payload, 'MAC_17')
    print('   pcall(payload,src) ok=' .. tostring(ok) .. ' ret=' .. tostring(r):sub(1,60) .. ' err=' .. tostring(e):sub(1,160))
    local ok2, r2, e2 = pcall(h, payload)
    print('   pcall(payload) ok=' .. tostring(ok2) .. ' ret=' .. tostring(r2):sub(1,60) .. ' err=' .. tostring(e2):sub(1,160))
    local ok3, r3, e3 = pcall(h, 'MAC_17', payload)
    print('   pcall(src,payload) ok=' .. tostring(ok3) .. ' ret=' .. tostring(r3):sub(1,60) .. ' err=' .. tostring(e3):sub(1,160))
  end
end
print('INTRO_DONE')
"""
rc,out,err=b.run("cat > /tmp/_ih.lua <<'IH'\n%s\nIH\n/usr/bin/eco /tmp/_ih.lua 2>&1; rm -f /tmp/_ih.lua"%INTROSPECT,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [3] build candidate(25) + key-negotiation(10) frames ==")
live = rpc("get_onbd_code",{}).get("onbd_code",{})
CODE, REMAIN = live.get("code",""), live.get("remain",0)
print("code=%s remain=%s" % (CODE, REMAIN))
if int(REMAIN or 0) < 150:
    rpc("set_onboard_code", {"code": CODE})
    time.sleep(3)
    live = rpc("get_onbd_code",{}).get("onbd_code",{})
    CODE, REMAIN = live.get("code",""), live.get("remain",0)
    print("renewed code=%s remain=%s" % (CODE, REMAIN))

BUILD = r"""
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local utils = require 'gl.mesh.utils'
local OUI = utils.get_gl_mesh_oui()
local function hx(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE = %s
local SALT = '0123456789abcdef'
local MSG_CANDIDATE = 25
local MSG_KEYNEG   = 10
local function gl_ie(oui_type, attrs)
  -- dd + u8len + OUI(3) + type(1) + attrs   (same layout as onbd.build_vie output minus the dd len recalc)
  local body = OUI .. string.char(oui_type) .. attrs
  return string.char(0xdd) .. string.char(#body) .. body
end
function fire(tag, mac, fmac, msg, attrs)
  local content = OUI .. string.pack('>I4', msg) .. gl_ie(msg, attrs)
  local c = i1905.cmdu_new(i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0x8400)
  c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fmac) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
  local okp, pkt = pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then print(tag..' L2='..#pkt..' '..hx(pkt)) end
end
for _, one in ipairs({ {'193','MAC_17','ac8fa9fa8261'}, {'195','MAC_24','e01f2bd1b381'} }) do
  local tag, mac, fmac = one[1], one[2], one[3]
  local proof = onbd.calc_proof(CODE, fmac, SALT)
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
             .. string.char(onbd.DATA_TYPE_SALT) .. SALT
             .. string.char(onbd.DATA_TYPE_PROOF) .. proof
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
             .. string.char(onbd.DATA_TYPE_NAME) .. tag
  fire('C25_'..tag, mac, fmac, MSG_CANDIDATE, attrs)
  fire('K10_'..tag, mac, fmac, MSG_KEYNEG, attrs)
end
print('BUILD_DONE code='..CODE)
"""
rc,out,err=b.run("cat > /tmp/_k.lua <<'KEOF'\n%s\nKEOF\n/usr/bin/eco /tmp/_k.lua 2>&1; rm -f /tmp/_k.lua"%(BUILD.replace("%s",json.dumps(CODE),1)),timeout=60)
lines={}
for ln in out.splitlines():
    if ln.startswith(('C25_','K10_')):
        toks = ln.split(' ')
        lines[toks[0]] = toks[-1].strip()  # last token is the hex
if err.strip(): print("BUILD ERR:", err.strip()[:300])
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
fr={}
for k,h in lines.items():
    if len(h) < 100:
        print('WARN: frame %s too short (%dB) - skipping' % (k, len(h)//2))
        continue
    mac = "MAC_17" if "193" in k else "MAC_24"
    fr[k]=Ether(dst="MAC_03",src=mac,type=0x893a)/Raw(load=bytes.fromhex(h))
print("framed: %s" % sorted(lines))

print("== [4] controlled fire during scan ==")
before=int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
print("trigger ->", json.dumps(rpc("trigger_onbd_scan",{}))[:60])
# sequence: candidate frames first (announce), then key-negotiation
seq=[fr.get('C25_193'), fr.get('K10_193'), fr.get('C25_195'), fr.get('K10_195')]
t0=time.time()
while time.time()-t0 < 100:
    for f in seq:
        if f is not None:
            try: sendp(f,iface=IF,loop=0,verbose=False)
            except Exception: pass
    time.sleep(8)
time.sleep(16)  # let the 120s window close for a verdict
out=bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'PRECONFIG|authorized|pending|candidat|add node|shared_key|KEY_NEGOTIATION|msg (10|25)|blocked|auth|scan (started|finished)' | head -30" % (before+1), t=40)
print("== gl-mesh verdict lines ==")
print(out if out.strip() else "(none)")

print("== [5] commit + state ==")
try:
    addres=rpc("add_nodes", {"nodes":[{"mac":"MAC_17","model":"Beacon 2","name":"193"},
                                       {"mac":"MAC_24","model":"Beacon 2","name":"195"}]})
    print("add_nodes ->", json.dumps(addres)[:220])
except Exception as e:
    print("add_nodes EXC:", str(e)[:120])
ws=rpc("get_wps_status",{})
print("wpslist:", json.dumps([(e.get("mac"),e.get("status"),e.get("last_status")) for e in ws.get("wpslist",[])]))
st=rpc("get_status",{})
print("status: onbd_scan=%s node_add=%s" % (st.get("onbd_scan_status"), st.get("node_add_status")))
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node").strip())
b.close()
print("DONE")


