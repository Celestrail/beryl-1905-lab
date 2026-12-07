"""Final adopt attempt, corrected protocol model:
 - the onboarding VIE travels inside a VENDOR_SPECIFIC CMDU (type 0x0004, gl-mesh IS subscribed to 0x04000000),
   NOT the AP_AUTOCONFIGURATION_SEARCH CMDU - OUI(9483c4) + VIE type byte 4 (AGENT_SCAN) + attrs(factory_mac + x25519 pubkey).
 - gl-mesh decodes gl_ie from the vendor TLV, parse_agent_scan_vie registers onbd_scan_agents during a triggered scan.
Steps: [A] remove my 2 MACs from the BLACK ACL (cleanup), [B] build+fire VENDOR_SPECIFIC agent-scan frames from both
beacon MACs (frames built on Beryl via eco for byte-correctness), [C] trigger_onbd_scan + capture gl-mesh verdict."""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, Ether, Raw, sendp
import gl_router as G
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out

print("== [A] cleanup: remove my 2 beacons from the BLACK acl ==")
out = bsh("echo 'before:'; cat /proc/gl-black_white_list/list; "
          "for s in 'del MAC_17' 'del MAC_24' 'delete MAC_17' 'delete MAC_24' 'rm MAC_17' 'rm MAC_24' 'remove 1' 'remove 2'; do "
          "  echo \"$s\" > /proc/gl-black_white_list/control; done; sleep 1; "
          "echo 'after:'; cat /proc/gl-black_white_list/list")
print(out)

print("== [B] build VENDOR_SPECIFIC agent-scan frames on Beryl ==")
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r=pcall(require,m); return o and r or nil end
local i1905 = req('gl.mesh.i1905'); local onbd = req('gl.mesh.onbd'); local utils = req('gl.mesh.utils'); local crypt = req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local OUI = utils.get_gl_mesh_oui()
local DFM, DP, DM = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

-- agent-scan VIE: try build_vie with string data (packed attrs)
local function agent_scan_vie(mac, pk, model)
  local fk = macb(mac)
  local data = string.char(DFM) .. fk .. string.char(DP) .. pk .. (model and (string.char(DM) .. model) or '')
  local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, data)
  if ok and type(vie)=='string' then
    return vie, 'module', ok
  end
  -- fallback: hand-roll [OUI_TYPE byte][attrs...] per the parse layout
  return string.char(onbd.OUI_TYPE_AGENT_SCAN) .. data, 'hand-rolled', false
end

local frames = {}
for i, pair in ipairs({{'193','MAC_17'},{'195','MAC_24'}}) do
  local tag, mac = pair[1], pair[2]
  local pk = crypt.gen_x25519_key()
  local vie, how = agent_scan_vie(mac, pk, 'Beacon 2')
  print(tag..' vie('..#vie..'B,'..how..') = '..hexb(vie))
  -- full CMDU: type=4 (VENDOR_SPECIFIC), TLV 11 = OUI + I4len + vie
  local c = i1905.cmdu_new(i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0xC0DE + tag)
  c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, macb(mac)) end)
  local content = OUI .. string.pack('>I4', #vie) .. vie
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
  local okp, pkt = pcall(function() return c:pack() end)
  if not okp or type(pkt)~='string' then print(tag..' PACK FAIL '..tostring(pkt)) else
    print(tag..' FRAME len='..#pkt..' = '..hexb(pkt))
    local fh=io.open('/tmp/_asf_'..tag..'.hex','w'); fh:write(hexb(pkt)); fh:close()
  end
end
print('BUILDER2_DONE')
"""
out = bsh("cat > /tmp/_asf.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_asf.lua 2>&1; rm -f /tmp/_asf.lua" % LUA)
print(out)

f193 = bsh("cat /tmp/_asf_193.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_asf_195.hex 2>/dev/null").strip()
print("fr193 bytes:", len(f193)//2, "| fr195 bytes:", len(f195)//2)
if not f193 or not f195:
    print("FRAME BUILD FAILED - aborting before wire emission")
    b.close(); sys.exit(0)

IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
F193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(f193))
F195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(f195))

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

stop = {"run": True}
sent = {"193":0, "195":0}
def pump(secs):
    end = time.time()+secs
    while stop["run"] and time.time() < end:
        for t, fr in (("193",F193),("195",F195)):
            try:
                sendp(fr, iface=IF, loop=0, verbose=False); sent[t]+=1
            except Exception: pass
        time.sleep(3)

print("== [C] fire 45s + trigger scan ==")
p = threading.Thread(target=pump, args=(45,), daemon=True); p.start()
time.sleep(6)
print("trigger_onbd_scan ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:120])
w = time.time()
while time.time() - w < 40:
    time.sleep(8)
    st = rpc_call("get_status", {})
    st = st.get("status", st) if isinstance(st, dict) else {}
    ws = rpc_call("get_wps_status", {})
    wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
    print("%s onbd=%s node_add=%s wps=%s" % (time.strftime("%H:%M:%S"), st.get("onbd_scan_status"), st.get("node_add_status"),
          sorted({(e.get("mac") if isinstance(e,dict) else e) for e in wl})))
stop["run"] = False
p.join(timeout=5)

print("\n== [D] verdict ==")
print("sent:", sent)
print(bsh("echo '--- gl-mesh agent-scan/adding lines ---'; grep -aE 'agent scan|adding agent|add nodes|PRECONFIG|candidat|blocked|direct' /var/log/gl-mesh /tmp/log/gl-mesh* 2>/dev/null | tail -15; "
          "echo '--- i1905d VENDOR RX from beacons ---'; grep -ah 'RX src' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -aE 'ac:8f:a9|e0:1f:2b' | grep '0x0004' | tail -4; "
          "echo '--- mesh_node proc ---'; cat /proc/gl-black_white_list/mesh_node; echo '--- acl list ---'; cat /proc/gl-black_white_list/list; "
          "echo '--- final wpslist/topology ---'"))
try:
    topo = rpc_call("get_topology", {})
    if isinstance(topo, dict):
        for k in ("nodes","agents"):
            if k in topo: print(k+":", json.dumps(topo[k])[:500])
except Exception as e:
    print("topo err", str(e)[:80])
b.close()
print("DONE")


