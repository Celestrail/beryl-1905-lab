"""Resolve MSG_TYPE numeric values + handler payload shapes, then fire PRECONFIG_CANDIDATE_ONLINE
   (+ KEY_NEGOTIATION) frames on the wire for 193 during a scan window.
 [1] eco dump: all MSG_TYPE_* values; msg_handlers / heartbeat_handlers numeric keys
 [2] pcall each msg_handlers entry with probe payloads -> error messages reveal expected fields
 [3] wire frame builder: OUI + I4(MSG_TYPE) + gl_ie(dd + I4len + OUI + sub_type + attrs)
     - PRECONFIG_CANDIDATE_ONLINE: attrs = FACTORY_MAC + MODEL + NAME + (code as PSK?)
     - KEY_NEGOTIATION: attrs = FACTORY_MAC + SALT + PROOF(calc_proof(code,fmac,salt))
 [4] controlled fire (193 first, ~3 rounds, single 120s scan window) + verdict lines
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

print("== [1] MSG_TYPE values + handler keys ==")
DUMP = r"""
local v = require 'gl.mesh.vendor'
local out = {}
for k,val in pairs(v) do
  if type(k)=='string' and k:match('^MSG_TYPE_') then out[#out+1] = ('%s=%d'):format(k,val) end
end
table.sort(out)
print(table.concat(out,' '))
local hh, mh = v.heartbeat_handlers, v.msg_handlers
local function keys(t) local ks={} for k in pairs(t or {}) do ks[#ks+1]=k end table.sort(ks) return ks end
print('msg_handlers keys: ' .. table.concat(keys(mh), ','))
print('heartbeat_handlers keys: ' .. table.concat(keys(hh), ','))
print('DUMP_DONE')
"""
rc,out,err=b.run("cat > /tmp/_mt.lua <<'MT'\n%s\nMT\n/usr/bin/eco /tmp/_mt.lua 2>&1; rm -f /tmp/_mt.lua"%DUMP,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [2] handler payload shapes (pcall probes) ==")
PROBE = r"""
local v = require 'gl.mesh.vendor'
local H = v.msg_handlers or {}
local function shape_probe(mt, label)
  local h = H[mt]
  if type(h) ~= 'function' then print('  ' .. label .. ': no handler for ' .. mt) return end
  -- try a minimal table; error text reveals expected fields
  local payloads = {
    {},
    { src_mac='ac8fa9fa8261' },
    { src='ac8fa9fa8261', mac='ac8fa9fa8261', factory_mac='ac8fa9fa8261' },
    { type=mt, attrs = {} },
    { attrs = { factory_mac='ac8fa9fa8261', model='Beacon 2' } },
    { gl_ie = string.rep('A', 40) },
    { data = string.rep('A', 40) },
  }
  for i,p in ipairs(payloads) do
    local ok, r, e = pcall(h, p)
    local es = tostring(e):gsub('\n.*','')
    print(('  %s payload%d -> ok=%s err=%s'):format(label, i, tostring(ok), es:sub(1,110)))
    if not ok and e:find('attempt to index') then
      -- show which field it tried to index
      print('    (index detail: ' .. tostring(e):sub(1,200) .. ')')
    end
  end
end
shape_probe(v.MSG_TYPE_PRECONFIG_CANDIDATE_ONLINE or 0, 'PRECONFIG_CANDIDATE_ONLINE')
shape_probe(v.MSG_TYPE_KEY_NEGOTIATION or 0, 'KEY_NEGOTIATION')
shape_probe(v.MSG_TYPE_JOIN_STATE_REPORT or 0, 'JOIN_STATE_REPORT')
print('PROBE_DONE')
"""
rc,out,err=b.run("cat > /tmp/_hp.lua <<'HP'\n%s\nHP\n/usr/bin/eco /tmp/_hp.lua 2>&1; rm -f /tmp/_hp.lua"%PROBE,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

b.close()
print("PHASE-A DONE (numeric types + handler shapes; wire fire is PHASE-B once shapes are known)")

