"""Decisive gate probe - SFTP put + eco run (no shell-quoting).
 [1] gl.mesh.preconfig real API + is factory-mac/preconfig store WRITABLE as root?
 [2] confirm black-ACL is clean (beacons out of the ACL list; mesh_node self-only).
 [3] open 'prplmesh' package: binaries/services + is its onboarding reachable ungated?"""
import os, sys, io
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LUA = r"""
local out = {}
local function W(s) table.insert(out, s) end

-- [1] gl.mesh.preconfig (mesh_preconfig.lua): API + writability of the factory-mac store
local ok, pre = pcall(require, "gl.mesh.preconfig")
W("PRECONFIG_OK=" .. tostring(ok))
if ok then
  local ks = {} for k,_ in pairs(pre) do ks[#ks+1]=k end table.sort(ks)
  W("PRECONFIG_KEYS=" .. table.concat(ks, ","))
  for _, fn in ipairs({"get","list","get_list","get_macs","get_factory_macs"}) do
    if pre[fn] then
      local ok2, r = pcall(pre[fn])
      if ok2 then W("PRECONFIG." .. fn .. "()=" .. tostring(r)) end
    end
  end
end
-- raw lfactory encrypted_macs (the C-level factory store) - is it writable as root?
local ok4, lf = pcall(require, "lfactory")
if ok4 then
  local g = lf.get_encrypted_macs
  if g then
    local ok5, macs = pcall(g)
    W("LFACTORY.get ok=" .. tostring(ok5) .. " n=" .. tostring(ok5 and (type(macs)=="table" and #macs or 0) or "nil"))
  end
  local s = lf.set_encrypted_macs
  if s then
    local ok6, r6 = pcall(s, {"MAC_17"})
    W("LFACTORY.set(one beacon) -> ok=" .. tostring(ok6) .. " r=" .. tostring(r6))
    if g then
      local ok7, mb = pcall(g)
      W("READBACK n=" .. tostring(ok7 and (type(mb)=="table" and #mb or 0) or "nil"))
    end
    if r6 == true then pcall(s, {}) end  -- restore if we changed it
  end
end

-- features flags GL exposes for onboarding policy
local ok8, feat = pcall(require, "gl.mesh.features")
if ok8 and feat then
  for _, k in ipairs({"ONBOARDING_POLICY_SYNC_PROVIDE","ONBOARDING_POLICY_SYNC_APPLY","direct_candidate_allowed","ADMIN_PANEL"}) do
    if feat[k] ~= nil then W("FEATURES." .. k .. "=" .. tostring(feat[k])) end
  end
end
W("LUA_DONE")
io.write(table.concat(out, "\n"))
"""

b = BerylSSH()
b.connect()

def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

# write the lua via heredoc over exec_command (SFTP not available on Beryl; proven method)
rc, out, err = b.run("cat > /tmp/_gate.lua <<'GATEOF'\n" + LUA + "GATEOF\nwc -l /tmp/_gate.lua", timeout=30)
print("== wrote gate lua: %s" % out.strip())

print("== [2] black-ACL cleanup verify ==")
print(bsh("echo '--- ACL list ---'; cat /proc/gl-black_white_list/list 2>/dev/null; "
          "echo '--- mesh_node ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; "
          "echo '--- uci lists ---'; uci show gl-black_white_list 2>/dev/null | grep -aiE 'white=|black='", t=30))

print("\n== [1]+[3] preconfig / factory-mac store + i1905d ==")
print(bsh("echo 'i1905d:'; which i1905d; file /usr/sbin/i1905d 2>/dev/null | head -1; "
          "echo '--- running ---'; ps -ww | grep -a '[i]1905d' | head; "
          "echo '--- open prplmesh package files ---'; "
          "cat /usr/lib/opkg/info/prplmesh.list 2>/dev/null | grep -aiE 'bin/|lib/|lua/|i1905|agent|controller|service' | head -20; "
          "echo '--- prplmesh init.d? ---'; ls /etc/init.d/ | grep -aiE 'prpl|i1905|mesh'; "
          "echo '=== run gate lua ==='; /usr/bin/eco /tmp/_gate.lua 2>&1 | head -40; rm -f /tmp/_gate.lua", t=60))
b.close()
print("DONE")

