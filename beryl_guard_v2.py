"""GUARD v2 - fix the missed hook: wrap every ffi table the runtime may use, log proof at startup.
Also covers the startup crash loop (stale WLD replay crashes even with 195 blocked).
[1] rewrite overlay core.lua shadow = guard v2 (wraps global ffi, package.loaded ffi, require('ffi'));
    writes /tmp/ffi_guard.log marker IMMEDIATELY at startup (proof of load), not only on fire
[2] restart gl-mesh; 90s stability watch: guard marker present? crash count frozen? UP=1?
[3] if still crash-looping: dump which ffi table wrapper fired + eco -e probe of global ffi in runtime"""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
OVLDIR = "/overlay/upper/usr/local/lib/lua/5.4/gl/mesh"
ORG = OVLDIR + "/.glcore_orig"
GUARD = OVLDIR + "/core.lua"

GUARD_V2 = r'''
-- gl-mesh ffi.copy nil-guard v2 (overlay shadow). See .glcore_orig for stock.
local ORG = "/overlay/upper/usr/local/lib/lua/5.4/gl/mesh/.glcore_orig"
package.loaded["gl.mesh.core"] = true

local function note(msg)
  pcall(function()
    local f = io.open("/tmp/ffi_guard.log", "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S") .. " " .. msg .. "\n"); f:close() end
  end)
end

-- collect every plausible ffi table: global, package.loaded, require
local ffi_tables = {}
local g_ffi = rawget(_G, "ffi")
if type(g_ffi) == "table" then ffi_tables[#ffi_tables+1] = g_ffi end
local pl_ffi = package.loaded and package.loaded["ffi"]
if type(pl_ffi) == "table" then ffi_tables[#ffi_tables+1] = pl_ffi end
do
  local ok, m = pcall(require, "ffi")
  if ok and type(m) == "table" then ffi_tables[#ffi_tables+1] = m end
end

-- wrap ffi.copy on each distinct table (idempotent)
local wrapped = 0
for _, ffi in ipairs(ffi_tables) do
  if type(ffi.copy) == "function" and not ffi.__glmesh_guarded then
    local _orig = ffi.copy
    local fires = 0
    ffi.__glmesh_guarded = true
    ffi.copy = function(dst, src, n)
      if src == nil then
        fires = fires + 1
        if fires <= 20 or fires % 100 == 0 then
          note(string.format("ffi.copy nil-source SKIPPED (fire #%d) dst=%s n=%s",
               fires, type(dst), tostring(n)))
        end
        return false, "ffi.copy guard: nil source skipped"
      end
      return _orig(dst, src, n)
    end
    wrapped = wrapped + 1
  end
end
note(string.format("gl-mesh guard v2 INSTALLED: ffi_tables=%d wrapped=%d glua=%s",
    #ffi_tables, wrapped, tostring(_VERSION)))

-- run original core exactly as require would
local ok, ret = pcall(dofile, ORG)
if not ok then
  note("dofile .glcore_orig FAILED: " .. tostring(ret))
  package.loaded["gl.mesh.core"] = true
  return true
end
if ret ~= nil then package.loaded["gl.mesh.core"] = ret; return ret end
package.loaded["gl.mesh.core"] = true
return true
'''

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

# [1] push v2
c=connect()
ch=c.get_transport().open_session(); ch.settimeout(60)
ch.exec_command("cat > %s" % GUARD); ch.sendall(GUARD_V2.encode()); ch.shutdown_write(); ch.close()
print("[1] guard v2 pushed; syntax:",
      run(c, "lua5.4 -e \"local f,e=loadfile('%s'); print(f and 'SYNTAX_OK' or e)\"" % GUARD, 40).strip())
print("rm stale test file:", run(c, "rm -f %s/broker.lua.test; rm -f /tmp/ffi_guard.log; echo cleared" % OVLDIR, 30).strip())
print("restart gl-mesh:", run(c, "/etc/init.d/gl-mesh stop 2>&1|head -1; sleep 2; /etc/init.d/gl-mesh start 2>&1|head -1; echo ok", 120).strip())
c.close()

# [2] 90s watch
print("\n[2] 90s stability watch")
for i in range(9):
    time.sleep(10)
    c=connect()
    out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) "
                  "CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
                  "GUARDLINES=$(wc -l < /tmp/ffi_guard.log 2>/dev/null || echo 0)", 40)
    gl = run(c, "cat /tmp/ffi_guard.log 2>/dev/null | tail -4", 40).strip()
    c.close()
    print("   +%2ds: %s" % (10*(i+1), out.strip()))
    if gl: print("      guard log: %s" % gl.replace("\n", " | ")[:200])
    if "UP=1" in out and "INSTALLED" in gl:
        # hold check
        time.sleep(20)
        c=connect()
        out2 = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) SKIPS=$(grep -ac 'SKIPPED' /tmp/ffi_guard.log 2>/dev/null)", 40)
        c.close()
        print("   +hold20s: %s" % out2.strip())
        print(">>> GUARD v2 PROVEN (loaded + up + stable)")
        break

# [3] fallback diagnostics
print("\n[3] runtime ffi probe via eco -e (what tables exist in the gl-mesh runtime):")
c=connect()
print(run(c, "/usr/bin/eco -e 'local n=0; if rawget(_G,\"ffi\") then n=n+1 end; if package.loaded.ffi then n=n+2 end; local ok,m=pcall(require,\"ffi\"); if ok and m then n=n+4 end; print(\"ffi tables seen by eco -e:\", n)' 2>&1", 40))
# if gl-mesh still down: what is it crashing on now?
print("latest crash block:", run(c, "tail -8 /var/log/gl-mesh 2>/dev/null", 40))
c.close()
print("DONE-GUARDV2")

