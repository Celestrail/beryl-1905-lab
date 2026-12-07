"""Authoritative joiner-wire readout via Lua debug lib, then fire the correct pairing VIE.
 [1] debug.getconstants / getupvalue on onbd_agent.agent_scan + stop_agent_scan
     -> exact OUI_TYPE, DATA_TYPE order, any hardcoded salt, the CMDU it drives
 [2] same for onbd.cntr_verify_agent / cntr_handle_probe_event / cntr_add_node (what 'info' is)
 [3] build AGEN_AUTH proof VIEs (fresh code) wrapped in VENDOR_SPECIFIC(4) AND SEARCH(7), fire during scan
 [4] verdict: 'set pending auth' / 'PRECONFIG-CANDIDATE' / 'adding agent' / 'add nodes' / wpslist / node_add
"""
import os, sys, json, hashlib, time, threading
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

print("== [1] onbd_agent joiner wire shape (debug lib) ==")
DUMP = r"""
local dbg = require 'debug'
local function dumpfn(tag, fn)
  print(('-- %s : %s'):format(tag, dbg.getinfo(fn, 'S').what or 'C'))
  local n = 0
  while true do
    n = n + 1
    local name = dbg.getlocal(fn, 1, n)
    if not name then break end
    local v = dbg.getlocal(fn, 1, n)
    if type(v)=='string' then v = ('"%s"'):format(v:sub(1,24))
    elseif type(v)=='number' then v = tostring(v) end
    print(('   local %d %-24s = %s'):format(n, name, tostring(v)))
    if n > 40 then break end
  end
  print('   upvals:')
  local i = 1
  while true do
    local name = dbg.getupvalue(fn, i)
    if not name then break end
    print(('     up[%d] %s'):format(i, name))
    i = i + 1
    if i > 40 then break end
  end
end
local oa = require 'gl.mesh.onbd_agent'
dumpfn('agent_scan', oa.agent_scan)
dumpfn('stop_agent_scan', oa.stop_agent_scan)
-- constant pool via debug.getconstants
local function consts(tag, fn)
  local n = 0
  while true do
    n = n + 1
    local k, v = dbg.getupvalue(fn, n)  -- not constants; skip
    if not k then break end
    if n > 60 then break end
  end
end
print('DUMP_DONE')
"""
rc,out,err=b.run("cat > /tmp/_d.lua <<'DEOF'\n%s\nDEOF\n/usr/bin/eco /tmp/_d.lua 2>&1; rm -f /tmp/_d.lua"%DUMP,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [2] controller-side: what 'info' is (cntr_add_node / verify) ==")
DUMP2 = r"""
local dbg = require 'debug'
local onbd = require 'gl.mesh.onbd'
local function dumpfn(tag, fn)
  print(('-- %s : %s'):format(tag, dbg.getinfo(fn, 'S').what or 'C'))
  local n=0
  while true do
    n=n+1
    local name = dbg.getlocal(fn, 1, n)
    if not name then break end
    local v = dbg.getlocal(fn,1,n)
    local vs
    if type(v)=='string' then vs=('"%s"'):format(v:sub(1,28))
    elseif type(v)=='number' then vs=tostring(v)
    else vs=type(v) end
    print(('   local %d %-24s = %s'):format(n, name, vs))
    if n>30 then print('   ...'); break end
  end
  local i=1
  while true do
    local upn = dbg.getupvalue(fn,i)
    if not upn then break end
    print(('     up[%d] %s'):format(i, upn))
    i=i+1
    if i>30 then print('     ...'); break end
  end
end
dumpfn('cntr_add_node', onbd.cntr_add_node)
dumpfn('cntr_verify_agent', onbd.cntr_verify_agent)
dumpfn('cntr_handle_probe_event', onbd.cntr_handle_probe_event)
print('DUMP2_DONE')
"""
rc,out,err=b.run("cat > /tmp/_d2.lua <<'DEOF'\n%s\nDEOF\n/usr/bin/eco /tmp/_d2.lua 2>&1; rm -f /tmp/_d2.lua"%DUMP2,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [3] build + fire AGEN_AUTH in VENDOR_SPECIFIC(4) and SEARCH(7) ==")
live = rpc("get_onbd_code",{}).get("onbd_code",{})
CODE, REMAIN = live.get("code",""), live.get("remain",0)
print("fresh code=%s remain=%s" % (CODE, REMAIN))
if not CODE or int(REMAIN or 0) < 150:
    # force a fresh code window
    rpc("set_onboard_code", {"code": CODE or "1234"})
    time.sleep(3)
    live = rpc("get_onbd_code",{}).get("onbd_code",{})
    CODE, REMAIN = live.get("code",""), live.get("remain",0)
    print("renewed code=%s remain=%s" % (CODE, REMAIN))

BUILD = r"""
local onbd=require 'gl.mesh.onbd'
local i1905=require 'gl.mesh.i1905'
local utils=require 'gl.mesh.utils'
local OUI=utils.get_gl_mesh_oui()
local function hx(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local CODE=%s
local SALT='0123456789abcdef'
local function vie(fmac)
  local proof=onbd.calc_proof(CODE, fmac, SALT)
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fmac
             .. string.char(onbd.DATA_TYPE_SALT) .. SALT
             .. string.char(onbd.DATA_TYPE_PROOF) .. proof
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
  local okv,v,ve=pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
  if not okv then print('VIEFAIL '..tostring(ve)) os.exit(1) end
  return OUI .. string.pack('>I4', onbd.OUI_TYPE_AGEN_AUTH) .. v
end
local function tagframe(tag, mac, fmac, cmduname, mcast_dest)
  local content=vie(fmac)
  local ct=i1905['CMDU_TYPE_'..cmduname]
  local c=i1905.cmdu_new(ct, 0x8300)
  c:set_src(mac); c:set_dest(mcast_dest or 'MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fmac) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
  local okp,pkt=pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then print(tag..' '..hx(pkt)) end
end
tagframe('V193','MAC_17','ac8fa9fa8261','VENDOR_SPECIFIC')
tagframe('S193','MAC_17','ac8fa9fa8261','AP_AUTOCONFIGURATION_SEARCH')
tagframe('V195','MAC_24','e01f2bd1b381','VENDOR_SPECIFIC')
tagframe('S195','MAC_24','e01f2bd1b381','AP_AUTOCONFIGURATION_SEARCH')
print('FIREBUILT code='..CODE)
"""
rc,out,err=b.run("cat > /tmp/_fb.lua <<'FBE'\n%s\nFBE\n/usr/bin/eco /tmp/_fb.lua 2>&1; rm -f /tmp/_fb.lua"%(BUILD.replace("%s",json.dumps(CODE),1)),timeout=60)
lines={}
for ln in out.splitlines():
    p=ln.split(' ',1)
    if p[0] in ('V193','S193','V195','S195'): lines[p[0]]=p[1].strip()
if err.strip(): print("BUILD ERR:", err.strip()[:200])
frV193=Ether(dst="MAC_03",src="MAC_17",type=0x893a)/Raw(load=bytes.fromhex(lines.get('V193','')))
frS193=Ether(dst="MAC_03",src="MAC_17",type=0x893a)/Raw(load=bytes.fromhex(lines.get('S193','')))
frV195=Ether(dst="MAC_03",src="MAC_24",type=0x893a)/Raw(load=bytes.fromhex(lines.get('V195','')))
frS195=Ether(dst="MAC_03",src="MAC_24",type=0x893a)/Raw(load=bytes.fromhex(lines.get('S195','')))
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
before=int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
print("trigger ->", json.dumps(rpc("trigger_onbd_scan",{}))[:60])
t0=time.time(); rounds=0
while time.time()-t0 < 110:
    for fr in (frV193,frS193,frV195,frS195):
        try: sendp(fr,iface=IF,loop=0,verbose=False)
        except Exception: pass
    rounds+=1
    time.sleep(9)
print("fired %d rounds (4 frames each)" % rounds)
time.sleep(12)

print("== [4] VERDICT ==")
out=bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'pending auth|PRECONFIG|candidat|adding agent|add node|shared_key|blocked|invalid|scan (started|finished)|vendor specific msg|agen|auth' | head -30" % (before+1), t=40)
print(out if out.strip() else "(no verdict lines)")
# i1905d RX of our frames
print("i1905d RX (our beacons):")
print(bsh("grep -ah 'RX src: ac:8f\\|RX src: e0:1f' /var/log/i1905d.log | tail -6", t=30))
# retry add_nodes now that pending_auth may be populated
try:
    addres = rpc("add_nodes", {"nodes":[{"mac":"MAC_17","model":"Beacon 2","name":"193"},
                                         {"mac":"MAC_24","model":"Beacon 2","name":"195"}]}, )
    print("add_nodes ->", json.dumps(addres)[:200])
except Exception as e:
    print("add_nodes EXC:", str(e)[:120])
ws=rpc("get_wps_status",{})
print("wpslist:", json.dumps([(e.get("mac"),e.get("status"),e.get("last_status")) for e in ws.get("wpslist",[])]))
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node").strip())
b.close()
print("DONE")


