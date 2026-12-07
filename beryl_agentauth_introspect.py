"""Introspect the agent-auth (code/proof) pairing path so I can drive cntr_add_node without ECDH.
 [1] ALL keys of gl.mesh.onbd + gl.mesh.onbd_agent + gl.mesh.i1905 (find the auth VIE builder / proof fns)
 [2] calc_proof signature: pcall with 1/2/3 args, report return type/length + errors
 [3] build_pubkey_vie_hex / build_vie / build_vie_hex signatures
 [4] i1905 CMDU_TYPE_* + TLV_TYPE_* numeric tables (which CMDU carries OUI_TYPE_AGEN_AUTH)
 [5] onbd_agent internal fn names + OUI_TYPE_AGEN_AUTH attr shape hints
 -> NO wire frames fired in this pass (avoid tripping AGENT_AUTH_FAIL_MAX)."""
import os, sys, json, hashlib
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

CODE = bsh("true", t=10)  # keep session
# current code (rolling) - capture now, use only as an example arg, not for firing
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
r = G.rpc("call",[sid,"mesh","get_onbd_code",{}])
code = (r.get("result") or {}).get("onbd_code",{}).get("code","0000")
remain = (r.get("result") or {}).get("onbd_code",{}).get("remain",0)
print("== live onbd_code for arg reference (NOT firing): %s (remain %s) ==" % (code, remain))

PROBE = r"""
local onbd   = require 'gl.mesh.onbd'
local ok_a, onbd_agent, ea = pcall(require, 'gl.mesh.onbd_agent')
local i1905  = require 'gl.mesh.i1905'
local crypt  = require 'gl.mesh.crypt'
local function hx(s) if type(s)~='string' then return tostring(s) end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end

print('== [1] module key sets ==')
local function dump(m, tag)
  if type(m)~='table' then print(('  %s: NOT A TABLE (%s)'):format(tag,tostring(m))) return end
  local k={} for kk in pairs(m) do k[#k+1]=kk end table.sort(k, function(a,bb) return tostring(a)<tostring(bb) end)
  print(('  %s (%d keys):'):format(tag, #k))
  for _,kk in ipairs(k) do print(('    %-34s %s'):format(tostring(kk), (type(m[kk])=='string' and ('s len '..#m[kk]) or type(m[kk])))) end
end
dump(onbd, 'gl.mesh.onbd')
print('onbd_agent ok='..tostring(ok_a)..' err='..tostring(ea))
if ok_a then dump(onbd_agent, 'gl.mesh.onbd_agent') end

print('== [2] calc_proof signature ==')
-- try a battery of arg shapes; report what works + return shape
local code_ref = @@CODE@@  -- live code string
local cases = {
  {'code-only string', function() return onbd.calc_proof(code_ref) end},
  {'code + salt(nil)', function() return onbd.calc_proof(code_ref, nil) end},
  {'code + salt(8B)',  function() return onbd.calc_proof(code_ref, string.rep('\00', 8)) end},
  {'code + salt(16B)', function() return onbd.calc_proof(code_ref, string.rep('\00', 16)) end},
  {'code + mac',       function() return onbd.calc_proof(code_ref, 'MAC_17') end},
  {'code + mac + salt',function() return onbd.calc_proof(code_ref, 'ac8fa9fa8261', string.rep('\00',16)) end},
}
for _,c in ipairs(cases) do
  local ok, r, e = pcall(c[2])
  if ok then
    print(('   %-16s -> ok  ret=%s len=%s hex=%s'):format(c[1], type(r), #(r or ''), hx(r or '')))
  else
    print(('   %-16s -> ERR %s'):format(c[1], tostring(e):sub(1,90)))
  end
end

print('== [3] vie builder signatures ==')
for _, nm in ipairs({'build_vie','build_vie_hex','build_pubkey_vie_hex','build_bh_vie_hex','parse_agent_scan_vie'}) do
  local f = onbd[nm]
  print(('   onbd.%s  type=%s'):format(nm, type(f)))
end
-- try building an OUI_TYPE_AGEN_AUTH vie to see what attrs it wants
local AUTH = onbd.OUI_TYPE_AGEN_AUTH or 3
local attrs = string.char(onbd.DATA_TYPE_PROOF or 3)..string.rep('P',16)
            .. string.char(onbd.DATA_TYPE_SALT or 2)..string.rep('S',16)
local okv, vie, ve = pcall(onbd.build_vie, AUTH, attrs)
print('   build_vie(AGEN_AUTH, proof+salt) ok='..tostring(okv)..' len='..tostring(vie and #vie or 0)..' err='..tostring(ve))
if okv and vie then print('   vie hex = '..hx(vie)) end

print('== [4] i1905 CMDU/TLV numeric tables ==')
local function dumpnum(m, pref, tag)
  local out={}
  for kk,vv in pairs(m) do
    if type(kk)=='string' and kk:match(pref) and type(vv)=='number' then out[#out+1]=('%s=%d'):format(kk,vv) end
  end
  table.sort(out)
  print(('   %s: %s'):format(tag, table.concat(out, ' ')))
end
dumpnum(i1905, '^CMDU_TYPE_', 'CMDU_TYPE_*')
dumpnum(i1905, '^TLV_TYPE_', 'TLV_TYPE_*')
dumpnum(onbd,  '^OUI_TYPE_', 'OUI_TYPE_* (onbd)')
dumpnum(onbd,  '^DATA_TYPE_', 'DATA_TYPE_* (onbd)')
-- any CMDU that smells like association/join/auth
print('   i1905 all CMDU strings: ')
for kk,vv in pairs(i1905) do if type(kk)=='string' and (kk:match('CMDU') or kk:match('JOIN') or kk:match('ASSOC') or kk:match('AUTH') or kk:match('NOTIF')) then print(('      %s = %s'):format(kk,tostring(vv))) end end

print('== [5] onbd_agent internals + auth attr hints ==')
if ok_a then
  print('   agent_scan / stop_agent_scan present: '..tostring(type(onbd_agent.agent_scan)..'/'..tostring(type(onbd_agent.stop_agent_scan))))
end
print('   onbd functions that mention proof/salt/auth: ')
for kk,vv in pairs(onbd) do
  if type(kk)=='string' and (kk:lower():match('proof') or kk:lower():match('auth') or kk:lower():match('salt') or kk:lower():match('code') or kk:lower():match('psk')) then
    print(('      %s = %s (%s)'):format(kk, tostring(vv):sub(1,30), type(vv)))
  end
end
print('PROBE_DONE')
"""
PROBE = PROBE.replace("@@CODE@@", json.dumps(code))
rc, out, err = b.run("cat > /tmp/_pp.lua <<'PEOF'\n%s\nPEOF\n/usr/bin/eco /tmp/_pp.lua 2>&1; rm -f /tmp/_pp.lua" % PROBE, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])
b.close()
print("DONE")


