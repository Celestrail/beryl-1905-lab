"""Shim feasibility probe on the VENDOR box (no reflash):
 [1] running gl-mesh procs' real env (LUA_PATH/package.path) - where shims must prepend
 [2] eco can loadfile the ORIGINAL bytecode onbd_controller + enumerate its function keys
 [3] find the candidate-decision function + its upvalues (the whitelist table + validator)
 [4] check validator object - what makes add_node_white_list_runtime_mac accept a mac"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] live gl-mesh env (LUA_PATH / package path / eco args) ==")
print(bsh("for p in $(pgrep -f 'gl-mesh' | head -3); do echo \"--- pid $p ---\"; "
          "tr '\\0' '\\n' < /proc/$p/environ 2>/dev/null | grep -aiE 'LUA|PATH|eco' | head -8; "
          "cat /proc/$p/cmdline 2>/dev/null | tr '\\0' ' '; echo; done; "
          "echo '--- init.d gl-mesh env lines ---'; grep -anE 'command|env|LUA|path' /etc/init.d/gl-mesh | head -15"))

print("== [2]+[3] eco: load original onbd_controller bytecode, inspect decision fn ==")
LUA = r"""
local eco_env = io.open("/proc/"..os.getenv("ECO_PID") and "" or "/dev/null") -- noop
local ok, m = pcall(require, "gl.mesh.onbd_controller")
io.write("onbd_controller require ok="..tostring(ok).." keys=")
if ok then
  local ks = {}
  for k,_ in pairs(m) do ks[#ks+1]=k end
  table.sort(ks)
  io.write(table.concat(ks,",").."\n")
  for k,v in pairs(m) do
    if type(v)=="function" then
      io.write(string.format("FN %s upvalues=", k))
      local ups = {}
      local i = 1
      while true do
        local n,vv = debug.getupvalue(v, i)
        if not n then break end
        ups[#ups+1] = n..":"..type(vv)
        i = i + 1
        if i > 40 then break end
      end
      io.write(table.concat(ups," | ").."\n")
    end
  end
end
io.write("PROBE_DONE\n")
"""
out = bsh("cat > /tmp/_probe.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_probe.lua 2>&1 | head -60; rm -f /tmp/_probe.lua" % LUA, t=60)
print(out)

print("== [4] validator object: what does add_node_white_list_runtime_mac check ==")
LUA2 = r"""
local ok, mu = pcall(require, "gl.mesh.mesh-utils")
if not ok then io.write("mesh-utils require fail: "..tostring(mu).."\n") end
if ok and mu.add_node_white_list_runtime_mac then
  local i=1
  while true do
    local n,vv = debug.getupvalue(mu.add_node_white_list_runtime_mac, i)
    if not n then break end
    if type(vv)=="table" then
      local ks={}
      for k,_ in pairs(vv) do ks[#ks+1]=tostring(k) end
      table.sort(ks)
      io.write(string.format("upvalue %s = table{%s}\n", n, table.concat(ks,",")))
    else
      io.write(string.format("upvalue %s = %s (%s)\n", n, tostring(vv), type(vv)))
    end
    i=i+1
    if i>20 then break end
  end
  -- try feeding the validator directly if it is a fn/field
  for n in ipairs({"validate","check","allowed","is_allowed","validate_mac"}) do
    local f = mu[n]
    if f then io.write("has fn "..n.." try ac8fa9 -> "..tostring(pcall(f, "MAC_17")).."\n") end
  end
end
io.write("VPROBE_DONE\n")
"""
print(bsh("cat > /tmp/_probe2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_probe2.lua 2>&1 | head -40; rm -f /tmp/_probe2.lua" % LUA2, t=60))
b.close()
print("DONE")

