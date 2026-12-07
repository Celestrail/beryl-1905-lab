"""OPTION 1 / PATCH — introspect gl.mesh.onbd under the REAL eco runtime (read-only).
gl-mesh untouched; 195 blocked. Gives exact exported gate symbols + arg counts for the overlay patch."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

PROBE = r'''
package.path='/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;'..package.path
package.cpath='/usr/local/lib/lua/5.4/?.so;/usr/lib/lua/?.so;'..package.cpath
local ok, onbd = pcall(require, 'gl.mesh.onbd')
if not ok then print('PCALL_ERR: '..tostring(onbd)); return end
print('loaded gl.mesh.onbd type='..type(onbd))
local ks={} for k,_ in pairs(onbd) do ks[#ks+1]=tostring(k) end; table.sort(ks)
print('KEYS ('..#ks..'): '..table.concat(ks,' '))
for _,n in ipairs({'OUI_TYPE_NONE','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_CNTR_BH','OUI_TYPE_AGEN_AUTH','OUI_TYPE_AGENT_SCAN','DATA_TYPE_PUBKEY','DATA_TYPE_MAC','DATA_TYPE_SALT','AGENT_AUTH_FAIL_MAX','ONBD_SCAN_TIMEOUT'}) do
  print(n..' = '..tostring(onbd[n]))
end
for _,name in ipairs({'direct_candidate_allowed','cntr_verify_agent','scan_accept','parse_agent_scan_vie','parse_agent_auth_vie','cntr_add_node','add_agent_to_pending_scan','collect_agent_scan_vies','cntr_set_vies','cntr_add_vie','cntr_finish_scan','cntr_trigger_scan','onbd_scan_agents','onbd_scan_status'}) do
  local f=onbd[name]
  if type(f)=='function' then
    local info=debug.getinfo(f,'un')
    print(string.format('FN %-26s nparams=%s isLua=%s src=%s', name, tostring(info.nparams), tostring(info.isLua), (info.source or ''):sub(1,60)))
  else
    print(string.format('FN %-26s not-fn (%s)', name, type(f)))
  end
end
-- also confirm which FILE backs this module
print('module file =', (debug.getinfo and 'n/a') )
'''

b = BerylSSH()
rc, out, err = b.run("cat > /tmp/_onbd_probe54.lua <<'AGNEOF'\n%s\nAGNEOF\nls -l /tmp/_onbd_probe54.lua" % PROBE, timeout=40)
print("probe file:", (out or "").strip())

# run under eco runtime with a timeout cap; clean shell quoting (outer double, inner single)
rc, out, err = b.run("timeout 30 /usr/bin/eco -e \"dofile('/tmp/_onbd_probe54.lua')\" 2>&1 | head -90", timeout=60)
print("\n=== gl.mesh.onbd introspection (eco runtime) ===")
print((out or "").strip() or "(empty)")
if (err or "").strip():
    print("ERR:", err[:400])

# sanity
rc3, out3, _ = b.run("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
                     "SKIPS=$(grep -ac SKIPPED /tmp/ffi_guard.log 2>/dev/null) BLOCK=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24')", timeout=60)
print("\n=== gl-mesh sanity (untouched) ===\n" + (out3 or "").strip())
b.close()
print("DONE")

