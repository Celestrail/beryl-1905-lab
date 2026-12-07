"""Confirm gl.mesh.core loads now + gl-mesh enters event loop (survives 40s timeout).
Clean dofile-based runs, island eco + island LD path. Then start the chain if core is OK."""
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

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"
LD = "export LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I)
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, GLUA, GLUA, GLUA))

def push(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

print("== [0] libuci resolution sanity ==")
print(run("ls -la %s/usr/lib/libuci.so %s/usr/local/lib/libuci.so 2>&1 | head -3; "
          "find %s -name 'libuci.so*' 2>/dev/null | head -4" % (I, I, I), t=40)[:300])
# fix the broken dir-symlink if a real file exists in island
print(run("[ -f %s/usr/lib/libuci.so ] || [ -L %s/usr/lib/libuci.so ] && [ -d $(readlink -f %s/usr/lib/libuci.so 2>/dev/null) ] && "
          "echo link-ok || { real=$(find %s -name 'libuci.so' -o -name 'libuci.so.*' 2>/dev/null | head -1); "
          "[ -n \"$real\" ] && { rm -f %s/usr/lib/libuci.so; ln -s \"$real\" %s/usr/lib/libuci.so && echo relinked-to $real; }; }"
          % (I, I, I, I, I, I), t=40)[:300])

print("\n== [1] require matrix v2 (uci + gl.mesh.core) ==")
code1 = PRE + ('local ok1,e1=pcall(require,"uci"); print("UCI:", ok1, tostring(e1):sub(1,150)); '
               'local ok2,e2=pcall(require,"gl.mesh.core"); print("CORE:", ok2, tostring(e2):sub(1,200))')
push("/tmp/_rm.lua", code1)
print(run("%s; %s -e \"dofile('/tmp/_rm.lua')\"" % (LD, ECO), t=60)[:700])

print("\n== [2] traced gl-mesh, 45s (survive timeout 124 = event loop alive) ==")
print(run("%s; timeout 45 %s -e \"dofile('/tmp/_tr_glmesh.lua')\"; echo RC=$?" % (LD, ECO), t=100)[:1800] or "(silent)")

print("\n== [3] post-state ==")
print("procs:", run("ps | grep -aE 'eco.*gl-mesh|eco.*i1905d|mtkmesh' | grep -av grep | head -5")[:400] or "(none - expected after timeout kill)")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -10", t=40)[:400])
print("gl-mesh log:", run("tail -12 /var/log/gl-mesh 2>/dev/null")[:500] or "(still none)")

print("\n== [4] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-CORETEST (CORE:true + RC=124 at 45s = mesh loop alive -> launch chain; CORE:false = next missing dep)")

