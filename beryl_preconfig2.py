"""Cleanly: (1) load gl.mesh.preconfig + dump its real API (no quoting bug),
 (2) find where the factory-mac / preconfig node list persists on disk,
 (3) read onbd_controller decision logic via the eco runtime (its real functions),
 (4) decide: open-the-gate vs sidecar."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

# Write the Lua probe body as a plain Python string (no nested single quotes), then drop it via a clean heredoc.
lua = (
"local ok, pre, perr = pcall(require, 'gl.mesh.preconfig')\n"
"io.write('preconfig ok='..tostring(ok))\n"
"if not ok then io.write(' err='..tostring(perr)..('\\n')) else\n"
"  local ks = {}\n"
"  for k,_ in pairs(pre) do ks[#ks+1]=k end\n"
"  table.sort(ks)\n"
"  io.write(' keys: '..table.concat(ks, ', ')..('\\n'))\n"
"  for k,v in pairs(pre) do\n"
"    io.write('  '..k..' = '..type(v)..('\\n'))\n"
"    if type(v)=='function' then\n"
"      local i, ups = 1, {}\n"
"      while true do local n,vv = debug.getupvalue(v,i) if not n then break end\n"
"        ups[#ups+1] = n..':'..type(vv) i=i+1 if i>15 then break end end\n"
"      io.write('     upvalues: '..table.concat(ups, ', ')..('\\n'))\n"
"    end\n"
"  end\n"
"end\n"
"io.write('PRE_DONE\\n')\n"
)
out = bsh("cat > /tmp/_pre.lua <<'LPEND'\n%s\nLPEND\n/usr/bin/eco /tmp/_pre.lua 2>&1 | head -40; rm -f /tmp/_pre.lua" % lua, t=60)
print("== [1] gl.mesh.preconfig real API ==")
print(out)

print("== [2] on-disk factory-mac / preconfig / node store (broad) ==")
print(bsh("ls -la /etc/config/gl-mesh /etc/amx/wld/ 2>/dev/null; echo '--- /tmp mesh state ---'; "
          "ls -la /tmp/ | grep -aiE 'mesh|onbd|preconfig|node|gl-' 2>/dev/null; "
          "echo '--- any json/db under /etc referencing factory or node macs ---'; "
          "grep -rliE 'factory_mac|direct_candidat|preconfig|node_add' /etc/config /etc/amx /usr/local/lib/lua 2>/dev/null | head; "
          "echo '--- /proc gl-black_white_list files ---'; ls -la /proc/gl-black_white_list/ 2>/dev/null; "
          "echo '--- control help ---'; echo '' > /proc/gl-black_white_list/control 2>/dev/null; "
          "echo 'help' > /proc/gl-black_white_list/control 2>/dev/null; sleep 0.5; cat /proc/gl-black_white_list/list 2>/dev/null", t=50))

print("== [3] onbd_controller.lua: readable? source or bytecode? ==")
print(bsh("head -c 40 /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua | od -An -c | head -3; "
          "echo '--- if source, show the candidate decision lines ---'; "
          "grep -anE 'direct_candidate|factory_mac|preconfig|blocked|candidate_allowed|onbd_scan_agents|adding agent' "
          "/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | head -30", t=40))

b.close()
print("DONE")
