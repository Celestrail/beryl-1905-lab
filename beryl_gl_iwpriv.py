"""Ship iwpriv.so via base64-over-stdin (no SFTP on open base); re-test gl.mesh.core + full gl-mesh main run."""
import os, sys, time, base64, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

ROOT = os.getcwd()
SRC = os.path.join(ROOT, "mtk4113_fs", "usr", "local", "lib", "lua", "5.4", "iwpriv.so")
data = open(SRC, "rb").read()
b64 = base64.b64encode(data).decode()
print("iwpriv.so size=%d sha256=%s b64len=%d" % (len(data), hashlib.sha256(data).hexdigest()[:16], len(b64)))

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def push_stdin(path, content):
    import paramiko
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("192.168.8.1", username="root", password=os.environ.get("GLPW", "__GLPW__"), port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=60)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)

print("\n== [1] ship iwpriv.so (b64) into Beryl NATIVE lua path ==")
rc = push_stdin("/tmp/iwpriv.so.b64", b64)
print("push rc=%s" % rc)
print(run("[ -e /usr/local/lib/lua/5.4/iwpriv.so ] || { mkdir -p /usr/local/lib/lua/5.4; base64 -d /tmp/iwpriv.so.b64 > /usr/local/lib/lua/5.4/iwpriv.so; chmod 755 /usr/local/lib/lua/5.4/iwpriv.so; }; "
          "ls -la /usr/local/lib/lua/5.4/iwpriv.so; sha256sum /usr/local/lib/lua/5.4/iwpriv.so | cut -c1-16; "
          "ldd /usr/local/lib/lua/5.4/iwpriv.so 2>&1 | head -6", t=60)[:600])

print("\n== [2] gl.mesh.core re-test (native path; cpath includes /usr/local/lib/lua/5.4) ==")
CORE = ('package.cpath="/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..'
        'package.cpath; package.path="/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..'
        'package.path; local ok,err=pcall(require,"gl.mesh.core"); print("CORE:",ok); if not ok then print(err) end')
print(run("%s; cd /; %s -e \"%s\" 2>&1 | head -30" % (LD, ECO, CORE), t=90)[:1200] or "(silent)")

print("\n== [3] gl-mesh FULL main-chunk 40s ==")
FULL = """package.cpath="/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..package.cpath
package.path="/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..package.path
local ok2,e2 = pcall(dofile,"%s/usr/sbin/gl-mesh")
if ok2 then print("MAIN-CLEAN-RETURN") else print("MAIN-ERR:", tostring(e2):sub(1,400)) end
"""
rc = push_stdin("/tmp/_full.lua", FULL % I)
print("push rc=%s" % rc)
print(run("%s; cd /; timeout 40 %s /tmp/_full.lua 2>&1 | head -30; echo RC=$?" % (LD, ECO), t=100)[:1600] or "(silent)")

print("\n== [4] post-state ==")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -10", t=40)[:500])
print("gl-mesh log:", run("tail -12 /var/log/gl-mesh 2>/dev/null")[:500] or "(none)")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-IWPRIV2 (CORE:true + gl-mesh reaches event-loop / ubus-register = chain start + i1905d + 195 adopt)")

