"""Un-truncated gl.mesh.core error + island lua audit; link missing lua dirs; retest core + gl-mesh full-run.
All lua files pushed via stdin (no shell-quoting of Lua). Beryl stays calm (foreground runs only)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def push(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)

CORETEST = """local GLUA="/opt/mtkmesh/island/usr/local/lib/lua/5.4"
package.path = GLUA.."/?.lua;"..GLUA.."/?/init.lua;"..package.path
package.cpath = GLUA.."/?.so;"..GLUA.."/?/init.so;"..package.cpath
local ok,err = pcall(require, "gl.mesh.core")
print("CORE:", ok)
if not ok then print(err:sub(1,800)) end
if ok then
  print("core loaded; running gl-mesh main chunk...")
  local m = require "gl.mesh.core"
end
"""
print("== [1] island lua 5.4 dir inventory (Beryl) ==")
print(run("ls %s/ | tr '\\n' ' '; echo; echo --linked-on-beryl--:; ls /usr/local/lib/lua/5.4/ | tr '\\n' ' '" % GLUA, t=40)[:800])

print("\n== [2] link ALL island lua subdirs + .so into beryl path (create-if-missing) ==")
print(run("D=/usr/local/lib/lua/5.4; S=%s; mkdir -p $D; for d in $S/*/; do b=$(basename $d); "
          "[ -e $D/$b ] || { ln -s $d $D/$b && echo LINKDIR $b; }; done; "
          "for f in $S/*.so; do b=$(basename $f); [ -e $D/$b ] || { ln -s $f $D/$b && echo LINK $b; }; done; echo linked; "
          "ls $D | tr '\\n' ' '" % GLUA, t=60)[:700])

print("\n== [3] untruncated core test ==")
rc = push("/tmp/_core.lua", CORETEST)
print("push rc=%s" % rc)
print(run("%s; cd /; %s /tmp/_core.lua 2>&1 | head -25" % (LD, ECO), t=90)[:1400] or "(silent)")

print("\n== [4] gl-mesh FULL main-chunk run, 40s, stdout visible ==")
FULL = """local GLUA="/opt/mtkmesh/island/usr/local/lib/lua/5.4"
package.path = GLUA.."/?.lua;"..GLUA.."/?/init.lua;"..package.path
package.cpath = GLUA.."/?.so;"..GLUA.."/?/init.so;"..package.cpath
print("PRELOAD-OK")
local chunk,e = loadfile("%s/usr/sbin/gl-mesh")
if not chunk then print("LOADFAIL", e) os.exit(1) end
local ok,err = pcall(chunk)
if ok then print("MAIN-RETURNED-CLEAN") else print("MAIN-ERR:", err) end
"""
rc = push("/tmp/_full.lua", FULL % I)
print(run("%s; cd /; timeout 40 %s /tmp/_full.lua 2>&1 | head -40; echo RC=$?" % (LD, ECO), t=100)[:1600] or "(silent)")

print("\n== [5] post-state + health ==")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -8", t=40)[:400])
print("gl-mesh log:", run("tail -10 /var/log/gl-mesh 2>/dev/null")[:400] or "(none)")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-FULL (MAIN-ERR text names next gap; MAIN-RETURNED-CLEAN = gl-mesh declined to run -> check UCI guard/validation)")

