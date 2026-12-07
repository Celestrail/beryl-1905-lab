"""Fix libuci.so dir-symlink -> real file; audit island GL C libs (lib vs usr/lib vs usr/local/lib); re-test uci + core + 45s gl-mesh survival."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, GLUA, GLUA, GLUA))

print("== [0] fix libuci symlink -> real file; audit island lib dirs ==")
print(run("rm -f %s/usr/lib/libuci.so; ln -s %s/lib/libuci.so %s/usr/lib/libuci.so; ls -la %s/usr/lib/libuci.so; "
          "echo --island/lib--:; ls %s/lib/ 2>/dev/null | tr '\\n' ' ' | head -c 600; echo; "
          "echo --usr/lib--:; ls %s/usr/lib/ | grep -aE 'lib' | tr '\\n' ' ' | head -c 600" % (I, I, I, I, I, I), t=60)[:1200])

print("\n== [1] require uci + gl.mesh.core (with island/lib in LD) ==")
print(run("%s; %s -e \"%s local ok1=pcall(function() return require('uci') end); local ok2=pcall(function() return require('gl.mesh.core') end); print('UCI:',ok1,' CORE:',ok2)\"" % (LD, ECO, PRE), t=60)[:500])

print("\n== [2] gl-mesh traced 45s (RC=124 = survives/event-loop) ==")
print(run("%s; timeout 45 %s -e \"dofile('/tmp/_tr_glmesh.lua')\"; echo RC=$?" % (LD, ECO), t=100)[:1800] or "(silent)")

print("\n== [3] post-state ==")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -12", t=40)[:500])
print("gl-mesh log:", run("tail -14 /var/log/gl-mesh 2>/dev/null")[:600] or "(none)")

print("\n== [4] i1905d traced 30s ==")
print(run("%s; timeout 30 %s -e \"dofile('/tmp/_tr_i1905d.lua')\"; echo RC=$?" % (LD, ECO), t=80)[:1500] or "(silent)")

print("\n== [5] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-UCI2 (UCI:true+CORE:true+RC=124 = GL event loop alive -> chain start + i1905d test + 195 adopt)")
