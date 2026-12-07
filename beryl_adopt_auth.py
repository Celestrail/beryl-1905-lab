"""Decisive adopt run: full 2-step agent flow.
 STEP 1 (on Beryl via eco): build OUI_TYPE_AGEN_AUTH VIE for each beacon:
   shared = x25519_ecdh(beacon_priv, cntr_pubkey); proof = calc_proof(shared, onbd_code);
   attrs = factory_mac + pubkey + proof (model optional) -> build_vie(OUI_TYPE_AGEN_AUTH, attrs)
 STEP 2 (PC): during a triggered scan, emit BOTH the AGENT_SCAN SEARCH/VS frames AND the AGENT_AUTH frames
   from 193 + 195 MACs; capture gl-mesh 'adding agent / add nodes success / agent auth' + scan verdict.
The onbd_code is read fresh from RPC in the same second the proof is computed (code rotates)."""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=90):
    rc,out,err = b.run(cmd, timeout=t)
    return out

# ---- read current onbd_code ----
def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

code = rpc_call("get_status", {}).get("status",{}).get("onbd_code")
print("onbd_code NOW:", json.dumps(code))
CODE = code.get("code") if isinstance(code, dict) else str(code)

# ---- STEP 1: build AGENT_AUTH frames on Beryl ----
LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local function req(m) local o,r = pcall(require,m) return o and r or nil end
local onbd = req('gl.mesh.onbd'); local crypt = req('gl.mesh.crypt'); local utils = req('gl.mesh.utils'); local i1905 = req('gl.mesh.i1905')
local function hexb(s) if type(s)~='string' then return 'NA' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local function unhex(h) local t={} for i=1,#h,2 do t[#t+1]=string.char(tonumber(h:sub(i,i+1),16)) end return table.concat(t) end
local OUI = utils.get_gl_mesh_oui()
local DFM, DP, DM, DPROOF = onbd.DATA_TYPE_FACTORY_MAC, onbd.DATA_TYPE_PUBKEY, onbd.DATA_TYPE_MODEL, onbd.DATA_TYPE_PROOF
local function macb(m) m=m:gsub(':','') local t={} for i=1,#m,2 do t[#t+1]=tonumber(m:sub(i,i+1),16) end return string.char(table.unpack(t)) end

print('CRYPT keys: '..(function() local ks={} for k in pairs(crypt) do ks[#ks+1]=k end return table.concat(ks,',') end)())
local ocp, cntr_pk = pcall(function() return onbd.cntr_get_pubkey() end)
print('cntr_get_pubkey ok='..tostring(ocp))
local CNTR_PUBKEY
if ocp and type(cntr_pk)=='string' then CNTR_PUBKEY = cntr_pk end
if not CNTR_PUBKEY then
  -- cntr pubkey may be a hex string; probe type
  if ocp and cntr_pk then CNTR_PUBKEY = (type(cntr_pk)=='string') and cntr_pk or nil end
end
print('CNTR_PUBKEY len='..(CNTR_PUBKEY and #CNTR_PUBKEY or 'nil'))

local CODE = os.getenv('AGENT_CODE') or ''
print('CODE='..CODE)

for _, pair in ipairs({{'193','MAC_17'},{'195','MAC_24'}}) do
  local tag, mac = pair[1], pair[2]
  local fk = macb(mac)
  local pk = crypt.gen_x25519_key()
  print(tag..' pk='..hexb(pk))
  local shared, o1, err1
  o1, shared = pcall(crypt.x25519_ecdh, pk, CNTR_PUBKEY or '')
  if not o1 then print(tag..' ECDH fail: '..tostring(shared)); shared = nil end
  local proof, o2
  if shared then
    o2, proof = pcall(function() return crypt.calc_proof(shared, CODE) end)
    if not o2 then print(tag..' calc_proof(shared,code) fail: '..tostring(proof))
      o2, proof = pcall(function() return crypt.calc_proof(shared, unhex(CODE), true) end)
      if not o2 then print(tag..' calc_proof variant fail: '..tostring(proof)); proof = nil end
    end
  end
  local attrs = string.char(DFM)..fk..string.char(DP)..pk
  if proof and type(proof)=='string' then attrs = attrs .. string.char(DPROOF) .. proof end
  if not proof then attrs = attrs .. string.char(DM)..'Beacon 2' end
  local ok, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
  if not ok then print(tag..' build AGENT_AUTH VIE FAIL: '..tostring(vie)); goto nxt end
  -- wrap in both CMDU shapes: VENDOR_SPECIFIC(4) + SEARCH(7)
  local c = i1905.cmdu_new(i1905.CMDU_TYPE_VENDOR_SPECIFIC, 0xC200 + (tag=='193' and 1 or 2))
  c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fk) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, OUI .. string.pack('>I4', #vie) .. vie) end)
  local okp, pkt = pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then
    print(tag..' AGENT_AUTH FRAME len='..#pkt..' = '..hexb(pkt))
    io.open('/tmp/_aa_'..tag..'.hex','w'):write(hexb(pkt))
  else
    print(tag..' AGENT_AUTH pack fail: '..tostring(pkt))
  end
  ::nxt::
end
print('AGENT_AUTH_BUILT')
"""
env = "AGENT_CODE=%s " % CODE
out = bsh("cat > /tmp/_aa.lua <<'AGNEOF'\n%s\nAGNEOF\n%senv AGENT_CODE=%s /usr/bin/eco /tmp/_aa.lua 2>&1; rm -f /tmp/_aa.lua" % (LUA, env, CODE))
print("==== BERYL AGENT_AUTH BUILD ====")
print(out if out.strip() else "(empty)")

aa193 = bsh("cat /tmp/_aa_193.hex 2>/dev/null").strip()
aa195 = bsh("cat /tmp/_aa_195.hex 2>/dev/null").strip()
if not aa193 or not aa195:
    print("AGENT_AUTH FRAMES NOT BUILT - abort wire step (report build output above)")
    b.close(); sys.exit(0)

from scapy.all import conf, Ether, Raw, sendp
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
A193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(aa193))
A195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(aa195))
# also re-emit the agent-scan VS frames alongside
s193 = bsh("cat /tmp/_fz_193_vs.hex 2>/dev/null").strip()
s195 = bsh("cat /tmp/_fz_195_vs.hex 2>/dev/null").strip()
FRAMES = [("aa193",A193),("aa195",A195)]
if s193: FRAMES.append(("as193", Ether(dst="MAC_03", src="MAC_17", type=0x893a)/Raw(load=bytes.fromhex(s193))))
if s195: FRAMES.append(("as195", Ether(dst="MAC_03", src="MAC_24", type=0x893a)/Raw(load=bytes.fromhex(s195))))

stop = {"run": True}
sent = {}
def pump(secs):
    end = time.time()+secs
    while stop["run"] and time.time() < end:
        for nm, fr in FRAMES:
            try: sendp(fr, iface=IF, loop=0, verbose=False); sent[nm]=sent.get(nm,0)+1
            except Exception: pass
        time.sleep(2.5)

print("== fire 40s (AGENT_AUTH + AGENT_SCAN) + trigger scan ==")
p = threading.Thread(target=pump, args=(40,), daemon=True); p.start()
time.sleep(5)
print("trigger_onbd_scan ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:100])
last=None
while p.is_alive():
    time.sleep(8)
    st = rpc_call("get_status", {})
    st = st.get("status", st) if isinstance(st, dict) else {}
    ws = rpc_call("get_wps_status", {})
    wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
    line = "onbd=%s node_add=%s wps=%s" % (st.get("onbd_scan_status"), st.get("node_add_status"),
          sorted({(e.get("mac") if isinstance(e,dict) else e) for e in wl}))
    if line != last:
        print("%s %s" % (time.strftime("%H:%M:%S"), line)); last = line
stop["run"]=False
p.join(timeout=5)
print("sent:", sent)
print("== FINAL: ", last if last else "(no poll)")

out = bsh("echo '--- gl-mesh agent events (newest) ---'; grep -ahE 'agent scan|adding agent|add nodes|agent auth|PRECONFIG|pending auth|verify|calc_proof|ECDH|ecdh' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -12; "
          "echo '--- scan verdicts ---'; grep -ahE 'onboarding scan' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -4; "
          "echo '--- i1905d RX agent-auth vs frames ---'; grep -ah 'RX src' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -aE 'ac:8f:a9|e0:1f:2b' | tail -6")
print(out if out.strip() else "(empty)")
try:
    ws = rpc_call("get_wps_status", {})
    print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws,dict) else ws)[:600])
except Exception as e:
    print("verdict rpc err", str(e)[:80])
b.close()
print("DONE")


