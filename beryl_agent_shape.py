"""Producer-side VIE shape: what a real joiner sends.
 [A] strings vendor.lua: the GL mesh msg-type table (MSG_TYPE_* numeric values)
 [B] require gl.mesh.onbd_agent under eco: its agent-scan VIE builder + i1905 wrap (exact bytes)
 [C] tlv.lua gl_ie encode: is the I4 field a msg-type or a length? (strings/strings of the module)
 [D] fire one corrected SEARCH with the agent-module's exact wrap, during a triggered scan;
     catch 'PRECONFIG-CANDIDATE / adding agent / add nodes' in the gl-mesh log."""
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
    return out if out.strip() else "(empty)"

print("== [A] vendor.lua msg-type table ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/vendor.lua | grep -aE 'MSG_TYPE_|HEARTBEAT|KEY_NEGOTIATION|PRECONFIG|ONBOARD' | sort -u | head -25; "
          "echo '--- context around msg_handlers (bytecode const pool order = values) ---'; "
          "strings -n 3 /usr/local/lib/lua/5.4/gl/mesh/vendor.lua | grep -aA2 -B2 'MSG_TYPE_HEARTBEAT' | head -20", t=50))

print("== [B] onbd_agent module: agent-scan VIE builder (producer bytes) ==")
AGENT = r"""
local ok, oa, err = pcall(require, 'gl.mesh.onbd_agent')
print('onbd_agent ok=' .. tostring(ok) .. ' err=' .. tostring(err))
if ok and type(oa) == 'table' then
  for k, v in pairs(oa) do print('  key: ' .. tostring(k) .. ' (' .. type(v) .. ')') end
end
-- also: crypt module pubkey gen + i1905 agent-style wrap (the joiner side)
local oki, i1905, e2 = pcall(require, 'gl.mesh.i1905')
print('i1905 ok=' .. tostring(oki))
local okc, crypt, e3 = pcall(require, 'gl.mesh.crypt')
print('crypt ok=' .. tostring(okc))
if oki and okc then
  local onbd = require 'gl.mesh.onbd'
  local macb = 'ac8fa9fa8261'
  local pk = crypt.gen_x25519_key()
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. mac:sub(0,0) -- placeholder no
  print('PLACEHOLDER')
end
"""
AGENT = r"""
local ok, oa, err = pcall(require, 'gl.mesh.onbd_agent')
print('onbd_agent ok=' .. tostring(ok) .. ' err=' .. tostring(err))
if ok and type(oa) == 'table' then
  for k, v in pairs(oa) do print('  key: ' .. tostring(k) .. ' (' .. type(v) .. ')') end
end
local oki, i1905, e2 = pcall(require, 'gl.mesh.i1905')
print('i1905 ok=' .. tostring(oki) .. ' err=' .. tostring(e2))
local okc, crypt, e3 = pcall(require, 'gl.mesh.crypt')
print('crypt ok=' .. tostring(okc))
if oki and okc then
  local onbd = require 'gl.mesh.onbd'
  local mac = 'MAC_17'
  local fk = mac:gsub(':', '')
  local pk = crypt.gen_x25519_key()
  local attrs = string.char(onbd.DATA_TYPE_FACTORY_MAC) .. fk
            .. string.char(onbd.DATA_TYPE_PUBKEY) .. pk
            .. string.char(onbd.DATA_TYPE_MODEL) .. 'Beacon 2'
  local okv, vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGENT_SCAN, attrs)
  print('build_vie ok=' .. tostring(okv))
  if okv then
    print('VIE hex (' .. #vie .. 'B) = ' .. vie)
    -- producer wrap per i1905 vendor TLV: OUI + I4(?) + vie  -> try BOTH I4=len and I4=msgtype4
    local utils = require 'gl.mesh.utils'
    local oui = utils.get_gl_mesh_oui()
    print('OUI = ' .. oui)
    local c1 = oui .. string.pack('>I4', #vie) .. vie
    local c2 = oui .. string.pack('>I4', 4) .. vie          -- OUI_TYPE_AGENT_SCAN as I4
    local c3 = oui .. vie                                    -- no I4 at all
    for label, content in pairs({len=c1, msgtype=c2, none=c3}) do
      local c = i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x7A00 + 1)
      c:set_src(mac); c:set_dest('MAC_03'); c:set_fid(0); c:set_last_fragment(true)
      pcall(function() c:set_relay_mcast(false) end)
      pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fk) end)
      pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, content) end)
      local okp, pkt = pcall(function() return c:pack() end)
      print(label .. ' pack=' .. tostring(okp))
      if okp then
        print(label .. ' FRAME = ' .. pkt)
        io.open('/tmp/_ag_' .. label .. '.hex', 'w'):write(pkt)
      end
    end
  end
end
print('AGENT_DONE')
"""
rc, out, err = b.run("cat > /tmp/_ag.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ag.lua 2>&1 | head -50; rm -f /tmp/_ag.lua" % AGENT, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:150])

print("== [C] tlv.lua gl_ie encode semantics ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/tlv.lua | grep -aiE 'gl_ie|encode|decode|I4|len_size|dd' | sort -u | head -15; "
          "echo '--- tlv.lua source head (if readable) ---'; head -c 40 /usr/local/lib/lua/5.4/gl/mesh/tlv.lua | od -c | head -3", t=40))

print("== [D] fire the agent-shaped frames during a triggered scan + verdict ==")
frames = {}
for label in ("len", "msgtype", "none"):
    h = bsh("cat /tmp/_ag_%s.hex 2>/dev/null" % label).strip()
    # hex file may contain the ASCII hex of the bytes (pack() returned a binary string written raw)
    # if it's binary, cat over ssh mangles; re-dump as hex
    h2 = bsh("xxd -p /tmp/_ag_%s.hex 2>/dev/null | tr -d '\\n'" % label).strip()
    frames[label] = h2
    print("frame %-8s bytes=%d head=%s" % (label, len(h2)//2, h2[:40]))
good = [l for l, h in frames.items() if len(h) > 100]
if not good:
    print("no usable agent-shaped frames - aborting wire step"); b.close(); print("DONE"); raise SystemExit

MAC193, MAC195 = "MAC_17", "MAC_24"
from scapy.all import conf, Ether, Raw, sendp
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
FR = []
for lbl in good:
    for mac in (MAC193, MAC195):
        FR.append((lbl + "-" + mac[:8],
                  Ether(dst="MAC_03", src=mac, type=0x893a) / Raw(load=bytes.fromhex(frames[lbl][:166]))))
# frames were built with 193's MAC; 195 needs its own (only 193's exist) - rebuild 195 quickly on-box? skip: fire 193-shaped for both, verdict is about candidate registration
def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

before = bsh("wc -l < /var/log/gl-mesh").strip() or "0"
stop = {"run": True}
def pump():
    end = time.time() + 40
    while stop["run"] and time.time() < end:
        for tag, fr in FR:
            try: sendp(fr, iface=IF, loop=0, verbose=False)
            except Exception: pass
        time.sleep(2.5)
p = threading.Thread(target=pump, daemon=True); p.start()
time.sleep(4)
print("trigger ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:60])
time.sleep(45); stop["run"] = False; p.join(timeout=5)
out = bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'PRECONFIG|adding agent|agent scan|candidat|add nodes|msg [0-9]+ |scan finished|invalid format' | head -25" % (int(before)+1), t=40)
print(out if out.strip() else "(no candidate/agent-scan lines in the window)")
ws = rpc_call("get_wps_status", {})
print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws, dict) else ws)[:300])
b.close()
print("DONE")


