"""Resolve the GL MSG_TYPE numeric table, then fire the real pairing messages.
 [1] eco: require gl.mesh.vendor / vendor_controller -> dump msg_handlers numeric keys (or any
     table whose string keys are MSG_TYPE_*), cross-check OUI_TYPE vs MSG_TYPE namespaces
 [2] if the handler table isn't exposed: disasm-trick - call vendor's internal dispatch? fallback:
     brute-force I4 values 0..24 in a SCAN window is too risky (fail budget) -> prefer [1]
 [3] FIRE (one controlled burst each, 193 only first):
       MSG_TYPE_PRECONFIG_CANDIDATE_ONLINE : attrs = FACTORY_MAC + MODEL + NAME
       MSG_TYPE_KEY_NEGOTIATION           : attrs = FACTORY_MAC + SALT + PROOF(code,fmac,salt) + MODEL
     as i1905 VENDOR_SPECIFIC(4) frames on Ethernet4, during a triggered scan
 [4] verdict: '[PRECONFIG-CANDIDATE] controller authorized', 'set pending auth', 'add nodes',
     node_add_status, wpslist - STOP at first success or first 'blocked'/auth-fail line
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

print("== [1] MSG_TYPE numeric table ==")
DUMP = r"""
local function numkeys(tag, t)
  if type(t) ~= 'table' then print(tag .. ': not a table (' .. type(t) .. ')') return end
  local ks = {}
  for k in pairs(t) do if type(k) == 'number' then ks[#ks+1] = k end end
  table.sort(ks)
  print(tag .. ' numeric keys: ' .. table.concat(ks, ','))
end
-- vendor dispatcher module candidates
local cands = {}
for _, m in ipairs({'gl.mesh.vendor','gl.mesh.vendor_controller','gl.mesh.vendor_agent',
                   'gl.mesh.mngt_proto','gl.mesh.onbd','gl.mesh.onbd_agent','gl.mesh.features'}) do
  local ok, mod, e = pcall(require, m)
  print(m .. ' -> ok=' .. tostring(ok) .. (ok and '' or (' err=' .. tostring(e):sub(1,60))))
  if ok and type(mod) == 'table' then
    numkeys('   ' .. m, mod)
    for k, v in pairs(mod) do
      if type(k) == 'string' and (k:match('msg') or k:match('handler') or k:match('MSG')) then
        print('   field ' .. k .. ' (' .. type(v) .. ')')
      end
    end
    cands[#cands+1] = m
  end
end
print('DUMP_DONE')
"""
rc,out,err=b.run("cat > /tmp/_mt.lua <<'MT'\n%s\nMT\n/usr/bin/eco /tmp/_mt.lua 2>&1; rm -f /tmp/_mt.lua"%DUMP,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

# Fallback: brute the numeric MSG_TYPE values from the gl-mesh log's own dispatch lines:
# fire nothing; instead read historical 'handle vendor specific msg N' lines to learn N -> meaning pairs
print("== historical msg-type dispatch evidence ==")
print(bsh("grep -ah 'handle vendor specific msg' /var/log/gl-mesh /tmp/log/gl-mesh.* 2>/dev/null | grep -oE 'msg [0-9]+ [A-Z_]+' | sort -u | head -30", t=40))

b.close()
print("PHASE-1 DONE")

