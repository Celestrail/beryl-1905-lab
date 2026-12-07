"""Test the code-pairing path (the alternative to ECDH that needs no controller keypair).
 [1] FULL gl.mesh.onbd constant table (all keys, real values) - any CODE/PIN/pairing OUI/DATA_TYPE
 [2] strings: onbd_agent + controller + mesh-utils + vendor_controller for code/pairing/pin/join/wps
 [3] current onbd_code value
 [4] controller log: how a candidate/candidate-authorized/code match is logged
 -> decides the exact wire shape to present the code from the beacon"""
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

print("== [1] FULL gl.mesh.onbd table ==")
FULL = r"""
local o = require 'gl.mesh.onbd'
local function hx(s) if type(s)~='string' then return tostring(s) end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local keys = {}
for k in pairs(o) do keys[#keys+1]=k end
table.sort(keys, function(a,bb) return tostring(a)<tostring(bb) end)
for _, k in ipairs(keys) do
  local v = o[k]
  if type(v)=='string' then print(('  %-32s = %s (hex %s)'):format(k, tostring(v):sub(1,20), hx(v)))
  else print(('  %-32s = %s (%s)'):format(k, tostring(v), type(v))) end
end
print('ONBD_FULL_DONE total=' .. #keys)
"""
rc, out, err = b.run("cat > /tmp/_of.lua <<'OFEF'\n%s\nOFEF\n/usr/bin/eco /tmp/_of.lua 2>&1; rm -f /tmp/_of.lua" % FULL, timeout=50)
print(out if out.strip() else "(empty)")

print("== [2] code/pairing/pin/join strings ==")
print(bsh("for f in onbd_agent onbd controller mesh-utils vendor_controller vendor i1905; do echo \"--- $f ---\"; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/$f.lua 2>/dev/null | grep -aiE 'code|pin|pair|join|wps|auth|provision' | sort -u | head -18; done", t=60))

print("== [3] current onbd_code ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None):
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
print(json.dumps(call("get_onbd_code", {})))

print("== [4] controller log: candidate / authorized / code-match patterns ==")
print(bsh("grep -aniE 'PRECONFIG|authorized|candidat|code match|code|adding agent|add nodes|pending|shared_key|verify' /var/log/gl-mesh 2>/dev/null | grep -aviE 'gl-mesh\\[[0-9]' | tail -25; "
          "echo '--- raw recent onboarding lines ---'; tail -n 40 /var/log/gl-mesh 2>/dev/null | grep -aiE 'onbd|agent|candidat|PRECONFIG|add node|verify|code' | tail -15", t=50))
b.close()
print("DONE")

