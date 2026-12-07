"""beryl_gl_store.py - READ-ONLY + controlled DM-store set test. gl-mesh NOT restarted.
 [1] WLD log TAIL for pid 7931 (new parse + initialized event at 12:18?)
 [2] who includes wld_definitions.odl (import chain across /etc/amx/wld)
 [3] amx.lua M.* API (lines 640-674): is there amx.set?
 [4] standalone USP: root-read of WiFi object; set Initialized=true; read-back
 [5] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] WLD log tail (fresh pid) ==")
print(R("tail -25 /var/log/gl-mesh-wld 2>/dev/null; echo ---sup-tail---; tail -8 /var/log/gl-wldsup.log 2>/dev/null", t=20)[0])
print(R("grep -a 'initialized\\|Initialized' /var/log/gl-mesh-wld 2>/dev/null | tail -4", t=20)[0])

print("\n== [2] wld_definitions.odl import chain ==")
print(R("grep -rn 'wld_definitions' /etc/amx/wld/ 2>/dev/null; echo ---includes-in-wld.odl---; grep -an 'include\\|import' /etc/amx/wld/wld.odl | head -15; echo ---includes-in-controller.odl---; grep -an 'include' /etc/amx/wld/controller.odl | head -20", t=20)[0])

print("\n== [3] amx.lua M API (tail) ==")
A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
print(R("grep -n '^function M\\.' " + A, t=15)[0])

# [4] standalone store test (USP channel; real round-trips via eco)
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
local t   = require 'eco.time'
local P = 'WiFi.'
local function dump(tag, v)
  local s = (type(v) == 'table') and (v) or (v)
  if type(v) == 'table' then
    local parts = {}
    for k, vv in pairs(v) do parts[#parts+1] = tostring(k)..'='..tostring(vv) end
    s = '{' .. table.concat(parts, ',') .. '}'
  end
  print('[S] ' .. tag .. ' = ' .. tostring(s))
end
eco.run(function()
  dump('root WiFi.', pcall(amx.get, P, ''))
  local a, v, e = pcall(function() local r, ee = amx.get(P, 'Initialized') return r, ee end)
  dump('get Initialized', a and v or e)
  print('--- set attempts ---')
  local ok1 = pcall(amx.set, P, 'Initialized', true)
  print('[S] amx.set exists-and-ran: ' .. tostring(ok1))
  local ok2, r2, e2 = pcall(function() local rr, ee = amx.call(P, '_set', { Initialized = true }) return rr, ee end)
  print('[S] amx.call _set: pcall=' .. tostring(ok2) .. ' ret=' .. tostring(r2) .. ' err=' .. tostring(e2))
  t.sleep(2)
  local a3, v3, e3 = pcall(function() local r, ee = amx.get(P, 'Initialized') return r, ee end)
  dump('read-back after set', a3 and v3 or e3)
  os.exit(0)
end)
"""
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/store_test.lua", timeout=20)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [4] DM-store root/read/set/read-back (USP, ~10s) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 15 /usr/bin/eco /tmp/store_test.lua 2>&1 | head -30", t=40)[0])

print("\n== [5] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-STORE (root-read reveals which WiFi props have values; set+read-back proves whether the store ACCEPTS writes)")
b.close()
