"""1) round-trip parse_agent_scan_vie(build_vie(...)) to confirm the exact VIE, 2) build both CMDU types
(type 4 VENDOR_SPECIFIC and type 7 SEARCH) with the verified VIE for 193+195, save hex to /tmp,
3) PC fires both onto Beryl br-lan, trigger_onbd_scan, capture gl-mesh verdict."""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out

# ---- STEP 1: verify + build frames on Beryl ----
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r=pcall(require,m) return o and r or nil end
local i1905 = req('gl.mesh.i1905'); local onbd = req('gl.mesh.onbd'); local utils = req('gl.mesh.utils'); local crypt = req('gl.mesh.crypt')
local function hexb(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local OUI = utils.get_gl_mesh_oui()
local DFM, DP, DM = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

local MACS = { {'193','MAC_17'}, {'195','MAC_24'} }

for _, pair in ipairs(MACS) do
  local tag, mac = pair[1], pair[2]
  local fk, pk, model = macb(mac), crypt.gen_x25519_key(), 'Beacon 2'
  local attrs = string.char(DFM) .. fk .. string.char(DP) .. pk .. string.char(DM) .. model
  local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
  print(tag..' build_vie ok='..tostring(ok))
  if not ok then print(tag..' BUILD FAIL '..tostring(vie)); goto nextbeacon end
  print(tag..' VIE bytes='..hexb(vie))
  local okp, res = pcall(onbd.parse_agent_scan_vie, vie)
  if okp and type(res)=='table' then
    print(tag..' ROUNDTRIP PARSE OK: fmac='..tostring(res.factory_mac)..' pklen='..tostring(type(res.pubkey)=='string' and #res.pubkey))
  else
    print(tag..' ROUNDTRIP parse result='..(okp and tostring(res) or 'ERR '..tostring(res):sub(1,80)))
  end
  ::nextbeacon::
end

-- build both CMDU variants per beacon with the module-built VIE (content = OUI + I4len + vie, matching Beryl's own vendor-TLV wire shape)
for _, pair in ipairs(MACS) do
  local tag, mac = pair[1], pair[2]
  local fk, pk = macb(mac), crypt.gen_x25519_key()
  local attrs = string.char(DFM) .. fk .. string.char(DP) .. pk .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
  local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
  if not ok then print(tag..' frame-build fail'); goto nxt end
  for vi, mtype in ipairs({{i1905.CMDU_TYPE_VENDOR_SPECIFIC,'vs'}, {i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH,'se'}}) do
    local c = i1905.cmdu_new(mtype[1], 0xC100 + vi * 8 + (tonumber(tag)==195 and 1 or 0))
    c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
    pcall(function() c:set_relay_mcast(false) end)
    pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fk) end)
    pcall(function() c:add_tlv_u8(i1905.TLV_TYPE_SEARCHED_ROLE, 0) end)
    local content = OUI .. string.pack('>I4', #vie) .. vie
    pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
    local okk, pkt = pcall(function() return c:pack() end)
    if okk and type(pkt)=='string' then
      print(tag..' '..mtype[2]..' FRAME len='..#pkt..' = '..hexb(pkt))
      io.open('/tmp/_fz_'..tag..'_'..mtype[2]..'.hex','w'):write(hexb(pkt))
    else
      print(tag..' '..mtype[2]..' PACK FAIL '..tostring(pkt))
    end
  end
  ::nxt::
end
print('BUILD2_DONE')
"""
out = bsh("cat > /tmp/_b2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_b2.lua 2>&1; rm -f /tmp/_b2.lua" % LUA)
print("==== BERYL BUILD ====")
print(out if out.strip() else "(empty)")

# pull the frames
fmap = {}
for tag in ("193","195"):
    for mname in ("vs","se"):
        hexstr = bsh("cat /tmp/_fz_%s_%s.hex 2>/dev/null" % (tag, mname)).strip()
        fmap[(tag,mname)] = hexstr
        print("frame %s/%s bytes: %d" % (tag, mname, len(hexstr)//2))
if not any(fmap.values()):
    print("NO FRAMES BUILT - aborting wire step"); b.close(); sys.exit(0)

# ---- STEP 2: fire both variants from PC + trigger scan + capture ----
from scapy.all import conf, Ether, Raw, sendp
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("iface:", IF)
def mk(hexstr, src):
    return Ether(dst="MAC_03", src=src, type=0x893a) / Raw(load=bytes.fromhex(hexstr))
FRAMES = []
for tag, mname in ((k[0], k[1]) for k in fmap if fmap[k]):
    src = "MAC_17" if tag=="193" else "MAC_24"
    FRAMES.append((tag+"_"+mname, mk(fmap[(tag,mname)], src)))
print("firing frames:", [f[0] for f in FRAMES])

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

stop = {"run": True}
sent = {}
def pump(secs):
    end = time.time()+secs
    n = 0
    while stop["run"] and time.time() < end:
        for nm, fr in FRAMES:
            try:
                sendp(fr, iface=IF, loop=0, verbose=False); sent[nm] = sent.get(nm,0)+1
            except Exception: pass
        n += 1
        time.sleep(2.5)

print("== fire 45s + trigger scan ==")
p = threading.Thread(target=pump, args=(45,), daemon=True); p.start()
time.sleep(6)
print("trigger_onbd_scan ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:120])
last = None
while time.time() > 0 and p.is_alive():
    time.sleep(10)
    st = rpc_call("get_status", {})
    st = st.get("status", st) if isinstance(st, dict) else {}
    ws = rpc_call("get_wps_status", {})
    wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
    line = "onbd=%s node_add=%s wps=%s" % (st.get("onbd_scan_status"), st.get("node_add_status"),
          sorted({(e.get("mac") if isinstance(e,dict) else e) for e in wl}))
    if line != last:
        print("%s %s" % (time.strftime("%H:%M:%S"), line)); last = line
stop["run"] = False
p.join(timeout=5)
print("sent:", sent)

print("\n== VERDICT ==")
out = bsh("echo '--- gl-mesh agent-scan/adding lines (new) ---'; grep -ahE 'agent scan|adding agent|add nodes|PRECONFIG|candidat|blocked|direct_candidate' /var/log/gl-mesh /tmp/log/gl-mesh* 2>/dev/null | tail -15; "
          "echo '--- i1905d new RX VENDOR/SEARCH from beacons ---'; grep -ah 'RX src' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -aE 'MAC_17|MAC_24' | tail -8; "
          "echo '--- wpslist ---'; ")
print(out)
try:
    ws = rpc_call("get_wps_status", {})
    print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws,dict) else ws)[:600])
    topo = rpc_call("get_topology", {})
    if isinstance(topo, dict):
        for k in ("nodes","agents"):
            if k in topo: print(k+":", json.dumps(topo[k])[:500])
except Exception as e:
    print("verdict rpc err", str(e)[:80])
b.close()
print("DONE")


