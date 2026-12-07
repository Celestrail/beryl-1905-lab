"""Precise pre-patch introspection: gl/mesh dir, topology+onbd exported fns + arg counts,
preconfig presence, /proc/gl-black_white_list, gl-mesh ubus methods. Read-only."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd,t=60):
    rc,o,e=b.run(cmd,timeout=t); return (o or "").strip()

print("== gl/mesh on-disk module list ==")
print(q("ls -1 /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null"))
print("preconfig.lua present?", q("ls /usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>&1"))

# introspect topology + onbd exported fns/args under eco
LUA = r"""
package.path='/usr/local/lib/lua/5.4/?.lua;'..package.path
package.cpath='/usr/local/lib/lua/5.4/?.so;'..package.cpath
for _,mod in ipairs({'gl.mesh.topology','gl.mesh.onbd'}) do
  local ok,M=pcall(require,mod)
  print('== '..mod..' ok='..tostring(ok))
  if ok and type(M)=='table' then
    for _,name in ipairs({'add_node_white_list_runtime_mac','direct_candidate_allowed','preconfig_enabled','set_preconfig','onbd_trigger','cntr_trigger_scan','cntr_add_node','onbd_scan_agents','cntr_set_vies','onbd_finish','force_add'}) do
      local f=M[name]
      if type(f)=='function' then
        local info=debug.getinfo(f,'un')
        print(string.format('   %-32s nparams=%s', name, tostring(info.nparams)))
      end
    end
    local ks={} for k,_ in pairs(M) do ks[#ks+1]=tostring(k) end; table.sort(ks)
    print('   ALL KEYS: '..table.concat(ks,' '))
  end
end
"""
print("\n== topology+onbd exported fns ==")
print(q("cat > /tmp/_topo.lua <<'AGNEOF'\n%s\nAGNEOF\ntimeout 30 /usr/bin/eco -e \"dofile('/tmp/_topo.lua')\" 2>&1 | head -60" % LUA, 70))

print("\n== /proc/gl-black_white_list ==")
print(q("ls -la /proc/gl-black_white_list/ 2>/dev/null; echo '--- control ---'; cat /proc/gl-black_white_list/control 2>/dev/null; echo '--- mesh_node ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; echo end"))

print("\n== gl-mesh ubus methods (correct syntax) ==")
print(q("ubus call gl-mesh 2>&1 | head -3; echo '--- methods ---'; ubus list; echo '--- try method names ---'; for m in status trigger_onbd_scan onbd_scan_status add_nodes get_topology enable_wps; do printf '%s: ' $m; ubus call gl-mesh $m '{}' 2>&1 | head -1 | head -c 60; echo; done", 90))
b.close()
print("DONE")
