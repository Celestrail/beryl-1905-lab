"""OPTION 1 / PATCH — introspect gl.mesh.onbd under the CORRECT 5.4 runtime (lua5.4 / eco),
read-only, so the overlay patch can target the real gate symbols. gl-mesh untouched, 195 blocked.
[1] require gl.mesh.onbd under lua5.4 (5.4 paths) + enumerate keys + OUI_TYPE_* + arg counts of gate fns
[2] if 5.4 standalone can't load (missing eco deps), try /usr/bin/eco -e same probe
[3] re-confirm 195 still blocked + gl-mesh stable"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA54 = r'''
package.path='/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;'..package.path
package.cpath='/usr/local/lib/lua/5.4/?.so;/usr/lib/lua/?.so;'..package.cpath
local ok, onbd = pcall(require, 'gl.mesh.onbd')
if not ok then
  print('PCALL_ERR: '..tostring(onbd)); return
end
print('loaded gl.mesh.onbd type='..type(onbd))
local ks={} for k,_ in pairs(onbd) do ks[#ks+1]=tostring(k) end; table.sort(ks)
print('KEYS ('..#ks..'): '..table.concat(ks,' '))
for _,n in ipairs({'OUI_TYPE_NONE','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_CNTR_BH','OUI_TYPE_AGEN_AUTH','OUI_TYPE_AGENT_SCAN',
  'DATA_TYPE_PUBKEY','DATA_TYPE_MAC','DATA_TYPE_SALT','AGENT_AUTH_FAIL_MAX','ONBD_SCAN_TIMEOUT'}) do
  print(n..' = '..tostring(onbd[n]))
end
-- gate function signatures
local want={'direct_candidate_allowed','cntr_verify_agent','scan_accept','parse_agent_scan_vie',
 'parse_agent_auth_vie','cntr_add_node','add_agent_to_pending_scan','collect_agent_scan_vies',
 'cntr_set_vies','cntr_add_vie','cntr_finish_scan','cntr_trigger_scan','onbd_scan_agents','onbd_scan_status'}
for _,name in ipairs(want) do
  local f=onbd[name]
  if type(f)=='function' then
    local info=debug.getinfo(f,'un')
    print(string.format('FN %-26s nparams=%s isLua=%s src=%s', name, tostring(info.nparams), tostring(info.isLua), (info.source or ''):sub(1,60)))
  else
    print(string.format('FN %-26s not-a-function (%s)', name, type(f)))
  end
end
'''

def heredoc(lua, remote, interp):
    return "cat > %s <<'AGNEOF'\n%s\nAGNEOF\n%s %s 2>&1; rc=$?; rm -f %s; exit $rc" % (remote, lua, interp, remote, remote)

b = BerylSSH()
print("=== [1] gl.mesh.onbd under lua5.4 ===")
rc, out, err = b.run(heredoc(LUA54, "/tmp/_onbd54.lua", "lua5.4"), timeout=90)
print((out or "").strip() or "(empty)")
if "not-a-function" in (out or "") or "PCALL_ERR" in (out or "") or "bad header" in (out or ""):
    print("\n=== [2] same probe under eco -e (full runtime deps) ===")
    LUA_ECO = "dofile('/tmp/_onbd54.lua')"
    rc2, out2, err2 = b.run("cat > /tmp/_onbdeco.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco -e '%s' 2>&1 | head -90" % (LUA54, LUA_ECO), timeout=90)
    print((out2 or "").strip()[:2500] or "(empty)")
print("\n=== [3] gl-mesh + block sanity (untouched) ===")
rc3, out3, _ = b.run("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
                     "SKIPS=$(grep -ac SKIPPED /tmp/ffi_guard.log 2>/dev/null) BLOCK=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24')", timeout=60)
print((out3 or "").strip())
b.close()
print("DONE")

