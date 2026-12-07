"""WPS-list breakthrough: both beacons now registered (model 'Beacon 2'). Drive adoption to completion:
 [1] full wpslist dump (untruncated) + /proc mesh_node
 [2] add_nodes RPC (candidates now have info) -> watch 'add nodes success'
 [3] ubus refresh_onbd_code -> capture the onboarding [CODE]
 [4] poll wpslist/node_add_status for 90s while re-firing both SEARCH frames
 [5] gl-mesh + i1905d log tail: KEY_NEGOTIATION / add nodes / onbd_code"""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

print("== [1] full wpslist + /proc mesh_node ==")
ws = rpc_call("get_wps_status", {})
print(json.dumps(ws, indent=1)[:1500])
print("mesh_node proc:", bsh("cat /proc/gl-black_white_list/mesh_node 2>/dev/null").strip() or "(empty)")

print("== [2] add_nodes RPC ==")
t0=time.time()
try:
    r = rpc_call("add_nodes", {"maclist":["MAC_17","MAC_24"]})
    print("add_nodes ->", json.dumps(r)[:300], "(%.1fs)" % (time.time()-t0))
except Exception as e:
    print("add_nodes EXC:", str(e)[:120])
print(bsh("sleep 3; grep -aE 'cntr_add_node|adding agent|add nodes' /var/log/gl-mesh | tail -8", t=40))

print("== [3] refresh_onbd_code ==")
print(bsh("ubus call gl-mesh refresh_onbd_code 2>&1; echo rc=$?", t=40))
print(bsh("grep -aiE 'onbd_code|onboard code' /var/log/gl-mesh | tail -6", t=30))

print("== [4] poll 90s with frames ==")
BUILD = r"""
local i1905 = require 'gl.mesh.i1905'
local onbd  = require 'gl.mesh.onbd'
local crypt = require 'gl.mesh.crypt'
local utils = require 'gl.mesh.utils'
local OUI = utils.get_gl_mesh_oui()
local function hexb(s) local out = {} for i=1,#s do out[#out+1]=string.format('%02x', s:byte(i)) end return table.concat(out) end
local function fire(tag, mac)
  local fk = mac:gsub(':', '')
  local pk = crypt.gen_x25519_key()
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fk
             .. string.char(onbd.DATA_TYPE_PUBKEY) .. pk
             .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
  local okv, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
  if not okv then print(tag .. ' VIEFAIL') return end
  local content = OUI .. string.pack('>I4', onbd.OUI_TYPE_AGENT_SCAN) .. vie
  local c = i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x7C00)
  c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fk) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
  local okp, pkt = pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then print(tag .. ' ' .. hexb(pkt)) end
end
fire('F193', 'MAC_17')
fire('F195', 'MAC_24')
"""
rc, out, err = b.run("cat > /tmp/_fb.lua <<'FBEOF'\n%s\nFBEOF\n/usr/bin/eco /tmp/_fb.lua 2>&1; rm -f /tmp/_fb.lua" % BUILD, timeout=60)
lines = {}
for ln in out.splitlines():
    p = ln.split(' ', 1)
    if p[0] in ('F193','F195'): lines[p[0]] = p[1].strip()
assert len(lines.get('F193','')) > 100 and len(lines.get('F195','')) > 100, "frame build failed: " + out[:300]

from scapy.all import conf, Ether, Raw, sendp
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
MAC193, MAC195 = "MAC_17", "MAC_24"
FR = [ Ether(dst="MAC_03", src=MAC193, type=0x893a)/Raw(load=bytes.fromhex(lines['F193'])),
       Ether(dst="MAC_03", src=MAC195, type=0x893a)/Raw(load=bytes.fromhex(lines['F195'])) ]
stop={"run":True}
def pump():
    end=time.time()+90
    while stop["run"] and time.time()<end:
        for fr in FR: sendp(fr, iface=IF, loop=0, verbose=False)
        time.sleep(3)
p=threading.Thread(target=pump,daemon=True); p.start()
time.sleep(3)
rpc_call("trigger_onbd_scan", {})
last=None
while p.is_alive():
    time.sleep(15)
    ws=rpc_call("get_wps_status", {}); wl=ws.get("wpslist",[]) if isinstance(ws,dict) else []
    st=rpc_call("get_status",{}); st=st.get("status",st) if isinstance(st,dict) else {}
    line=json.dumps([(e.get("mac"),e.get("status")) for e in wl]) + " onbd=%s node_add=%s" % (st.get("onbd_scan_status"), st.get("node_add_status"))
    if line!=last: print(time.strftime("%H:%M:%S"), line); last=line
stop["run"]=False; p.join(timeout=6)
ws=rpc_call("get_wps_status", {}); print("final wpslist:", json.dumps(ws)[:800])

print("== [5] log tails ==")
print(bsh("grep -aE 'KEY_NEGOTIATION|adding agent|add nodes|onbd_code|PRECONFIG|adopt' /var/log/gl-mesh | tail -15", t=30))
print(bsh("tail -n 12 /var/log/i1905d.log 2>/dev/null | grep -avE 'TOPOLOGY|HEARTBEAT' | head -8", t=30))
b.close()
print("DONE")


