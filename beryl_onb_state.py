"""Read the controller onboarding STATE (where salt/pubkey/pending live) - read-only.
 [1] gl-mesh RPC onbd_status / onb_status / get_status full (the onboarding state: salt? pending? code?)
 [2] eco: cntr_get_scan_status() + onbd_agent full key dump (code-pairing fns) + calc_proof arg semantics
 [3] UCI: any salt/code option in gl-mesh base or a sibling config
 [4] does the onbd_code 'remain' encode a salt? (call get_onbd_code twice, compare full JSON incl any salt field)
"""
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

def rpc(m,p=None,svc="mesh"):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch=G.rpc("challenge",{"username":"root"})["result"]; cr=G.sha256_crypt(os.environ.get("GLPW","__GLPW__"),ch["salt"])
    sid=G.rpc("login",{"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r=G.rpc("call",[sid,svc,m]+([p] if p is not None else [])); return r.get("result", r.get("error"))

print("== [1] onboarding-state RPCs ==")
for svc,m in (("mesh","get_onbd_code"),("mesh","onbd_status"),("mesh","get_onb_status"),
              ("mesh","get_onbd_status"),("mesh","get_pending_nodes"),("mesh","get_preconfig"),
              ("mesh","get_status"),("onbd","get_status"),("onbd","onb_status")):
    try:
        r = rpc(m,{},svc)
        print("  %s.%s -> %s" % (svc,m, json.dumps(r)[:400]))
    except Exception as e:
        print("  %s.%s EXC %s" % (svc,m,str(e)[:80]))

print("== [2] eco: cntr_get_scan_status + onbd_agent code-pairing surface ==")
ECO = r"""
local onbd = require 'gl.mesh.onbd'
local function hx(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
-- cntr_get_scan_status: pcall zero-arg + likely arg shapes
for _,f in ipairs({
  {'get_scan_status(0)', function() return onbd.cntr_get_scan_status() end},
}) do
  local ok,r,e = pcall(f[2])
  print(('%s -> ok=%s ret=%s err=%s'):format(f[1], tostring(ok),
    (type(r)=='table' and ('tbl '..tostring(next(r))) or tostring(r)):sub(1,60), tostring(e):sub(1,60)))
end
-- onbd_agent: full key dump (code-pairing fns)
local ok,oa,e = pcall(require,'gl.mesh.onbd_agent')
print('onbd_agent ok='..tostring(ok))
if ok then
  for k,v in pairs(oa) do print('  agent.'..k..' ('..type(v)..')') end
  -- pcall the code-pairing fns to learn signatures
  for _,nm in ipairs({'on_pairing_success','agent_code','pair','code_pair','pairing','start_pairing','onbd_code','wps_state'}) do
    if type(oa[nm])=='function' then
      local ok2,r2,e2 = pcall(oa[nm])
      print('   pcall '..nm..'() -> ok='..tostring(ok2)..' err='..tostring(e2):sub(1,80))
    end
  end
end
-- calc_proof: what does it actually hash? (try salt of different types + confirm it ignores >16B salt)
local p_empty = onbd.calc_proof('0000','deadbeefcafe','')
local p_zeros16 = onbd.calc_proof('0000','deadbeefcafe', string.rep('\00',16))
local p_32B    = onbd.calc_proof('0000','deadbeefcafe', string.rep('\00',32))
print('calc_proof salt sensitivity: empty=='..tostring(p_empty==p_zeros16)..' zeros16=='..tostring(p_zeros16==p_32B))
print('calc_proof proof len='..#(p_empty or ''))
-- the code is 4 digits; is calc_proof(code, fmac, salt) where code is STRING or NUMBER?
local pa = pcall(function() return onbd.calc_proof(0000,'deadbeefcafe','') end)
print('calc_proof numeric-code ok='..tostring(pa))
print('ECO_DONE')
"""
rc,out,err=b.run("cat > /tmp/_st.lua <<'ST'\n%s\nST\n/usr/bin/eco /tmp/_st.lua 2>&1; rm -f /tmp/_st.lua"%ECO,timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:300])

print("== [3] UCI: salt/code option anywhere in gl-mesh or sibling ==")
print(bsh("uci show gl-mesh 2>/dev/null | grep -aiE 'salt|code|pair|onbd|pending|candidat|allowed|direct' ; "
          "echo '(empty above = none)'; echo '--- sibling configs ---'; "
          "for c in gl-mesh gl_block gl_category; do uci show $c 2>/dev/null | grep -aiE 'salt|pair|onbd' && echo \"(in $c)\"; done; "
          "echo '--- /tmp/.uci/gl-mesh (committed live tree) ---'; cat /tmp/.uci/gl-mesh 2>/dev/null | head -30", t=50))

print("== [4] get_onbd_code twice: full JSON (any salt/pairing field) ==")
for i in range(2):
    print("  call%d: %s" % (i, json.dumps(rpc("get_onbd_code",{}))))
b.close()
print("DONE")

