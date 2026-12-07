"""Introspect the embedded gl.mesh.preconfig module from OUTSIDE the gl-mesh process
   (via eco, which has the same package.preload), dump its API + upvalues + getter results.
   Then: [B] add 'mac' options to my UCI node sections + reload gl-black_white_list, re-check /proc."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

INTRO = r"""
local ok, pre, err = pcall(require, 'gl.mesh.preconfig')
print('require gl.mesh.preconfig ok=' .. tostring(ok) .. ' err=' .. tostring(err))
if ok then
  print('type=' .. type(pre))
  if type(pre) == 'table' then
    print('--- keys ---')
    for k, v in pairs(pre) do print('  ' .. tostring(k) .. ' = ' .. type(v)) end
    print('--- function upvalues ---')
    for k, v in pairs(pre) do
      if type(v) == 'function' then
        local ups = {}
        local i = 1
        while true do
          local n, addr = debug.getupvalue(v, i)
          if not n then break end
          ups[#ups + 1] = n .. '=' .. type(addr)
          i = i + 1
        end
        print('  fn ' .. tostring(k) .. ' ups: ' .. (table.concat(ups, ' ') or '(none)'))
      end
    end
    print('--- safe getter calls ---')
    for _, name in ipairs({ 'get', 'list', 'allowed', 'allowed_factory_macs', 'nodes',
                            'is_enabled', 'enabled', 'state', 'get_state', 'get_status',
                            'get_policy', 'policy', 'apply', 'set' }) do
      if pre[name] and name ~= 'apply' and name ~= 'set' then
        local okv, r = pcall(pre[name])
        if okv then print('  ' .. name .. ' -> ' .. tostring(r)) end
      end
    end
  end
end
"""

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A] preconfig module introspection (via eco) ==")
rc, out, err = b.run("cat > /tmp/_pre.lua <<'PEOF'\n%s\nPEOF\n/usr/bin/eco /tmp/_pre.lua 2>&1 | head -60; rm -f /tmp/_pre.lua" % INTRO, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err.strip()[:200])

print("== [B] UCI node sections: add 'mac' options + reload acl service ==")
print(bsh("uci set gl-mesh.@node[0].mac='MAC_17' 2>/dev/null; "
          "uci set gl-mesh.@node[1].mac='MAC_24' 2>/dev/null; "
          "uci commit gl-mesh; echo commit_rc=$?; "
          "/etc/init.d/gl-black_white_list restart 2>&1 | head -3; sleep 2; "
          "echo '--- mesh_node now ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; "
          "echo '--- control list ---'; cat /proc/gl-black_white_list/list 2>/dev/null; "
          "echo '--- gl-mesh log: whitelist sync lines ---'; "
          "tail -n 40 /var/log/gl-mesh 2>/dev/null | grep -aiE 'white|preconfig|node|sync' | tail -8", t=50))

b.close()
print("DONE")

