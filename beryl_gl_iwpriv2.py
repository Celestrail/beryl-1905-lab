"""Decode iwpriv.so via Lua b64-decoder (no busybox base64), verify sha, combined cpath (island GLUA + native),
re-test gl.mesh.core + full gl-mesh main run. All Lua pushed via cat>file; zero nested -e quoting."""
import os, sys, time, base64, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

ROOT = os.getcwd()
SRC = os.path.join(ROOT, "mtk4113_fs", "usr", "local", "lib", "lua", "5.4", "iwpriv.so")
data = open(SRC, "rb").read()
sha = hashlib.sha256(data).hexdigest()
print("iwpriv.so size=%d sha256=%s" % (len(data), sha[:16]))

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def push(path, content):
    import paramiko
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("192.168.8.1", username="root", password=os.environ.get("GLPW", "__GLPW__"),
              port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=60)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"
NAT = "/usr/local/lib/lua/5.4"
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)
COMBO = ('package.cpath="%s/?.so;%s/?/init.so;%s/?.so;%s/?/init.so;"..package.cpath; '
         'package.path="%s/?.lua;%s/?/init.lua;"..package.path; ' % (GLUA, GLUA, NAT, NAT, GLUA, NAT))

print("\n== [1] Lua-side base64 decode of iwpriv.so -> native path ==")
DEC = '''local f = io.open("/tmp/iwpriv.so.b64", "r")
local s = f:read("*a"); f:close()
s = s:gsub("[^%w%/+] ", "")  -- strip whitespace
local b = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local rev = {}
for i = 1, #b do rev[b:sub(i, i)] = i - 1 end
local out, i = {}, 1
while i + 3 <= #s do
  local v = 0
  for c = 1, 4 do v = v * 64 + (rev[s:sub(i + c - 1, i + c - 1)] or 0) end
  out[#out + 1] = string.char(math.floor(v / 64^2) % 256, math.floor(v / 64) % 256, v % 256)
  i = i + 4
end
local tail = s:sub(i)
local tpad = {[" "] = 0, ["="] = 0}
local o = io.open("%s/iwpriv.so", "w")
o:write(table.concat(out)); o:close()
print("decoded-bytes:", #table.concat(out), "tail:", tail)
''' % NAT
rc = push("/tmp/_b64dec.lua", DEC)
print(run("%s; cd /; %s /tmp/_b64dec.lua 2>&1; chmod 755 %s/iwpriv.so; sha256sum %s/iwpriv.so | cut -c1-16" % (LD, ECO, NAT, NAT), t=90)[:600])
print("expect sha prefix:", sha[:16])

print("\n== [2] ldd iwpriv.so (combined LD) ==")
print(run("LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib ldd %s/iwpriv.so 2>&1 | head -8" % (I, I, I, NAT), t=60)[:600])

print("\n== [3] gl.mesh.core with COMBO cpath ==")
rc = push("/tmp/_core2.lua", COMBO + 'local ok,err=pcall(require,"gl.mesh.core"); print("CORE:",ok); if not ok then print(tostring(err):sub(1,900)) end')
print(run("%s; cd /; %s /tmp/_core2.lua 2>&1 | head -30" % (LD, ECO), t=90)[:1400] or "(silent)")

print("\n== [4] gl-mesh FULL main-chunk 40s (COMBO cpath) ==")
FULL = COMBO + '''local ok2,e2 = pcall(dofile,"%s/usr/sbin/gl-mesh")
if ok2 then print("MAIN-CLEAN-RETURN") else print("MAIN-ERR:", tostring(e2):sub(1,400)) end
''' % I
rc = push("/tmp/_full2.lua", FULL)
print(run("%s; cd /; timeout 40 %s /tmp/_full2.lua 2>&1 | head -30; echo RC=$?" % (LD, ECO), t=100)[:1600] or "(silent)")

print("\n== [5] i1905d FULL main-chunk 30s (COMBO cpath) ==")
I19 = COMBO + '''local ok2,e2 = pcall(dofile,"%s/usr/sbin/i1905d")
if ok2 then print("I19-CLEAN-RETURN") else print("I19-ERR:", tostring(e2):sub(1,400)) end
''' % I
rc = push("/tmp/_i19.lua", I19)
print(run("%s; cd /; timeout 30 %s /tmp/_i19.lua 2>&1 | head -20; echo RC=$?" % (LD, ECO), t=80)[:1000] or "(silent)")

print("\n== [6] post-state + health ==")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -10", t=40)[:500])
print("gl-mesh log:", run("tail -12 /var/log/gl-mesh 2>/dev/null")[:500] or "(none)")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-IWPRIV3 (CORE:true + MAIN/I19 reaching event loop = chain start + 195 adopt)")

