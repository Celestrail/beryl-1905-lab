"""Fix the uci.so module load: full error + NEEDED + provide GL libuci inside the island (island-local links only).
[1] full require-uci error (untruncated) via island eco
[2] NEEDED of island uci.so (strings) + libuci presence in island/usr/lib vs Beryl /usr/lib
[3] link GL libuci into island/usr/lib if missing (symlink from Beryl's if soname-compatible, else report gap)
[4] re-test require uci + gl.mesh.core
[5] same for libubus/libubox if they fail (check eco ubus module already OK -> ubus fine)
[6] then retry full traced gl-mesh (20s) to see next failure point (or success)
[7] health."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=120, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"
GLUA = I + "/usr/local/lib/lua/5.4"
ECO = I + "/usr/bin/eco"
LD = "export LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I)
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, GLUA, GLUA, GLUA))

print("== [1] FULL require-uci error ==")
print(run('%s; %s -e "%s local ok,err=pcall(require,"uci"); print("UCI:", ok, err)"' % (LD, ECO, PRE), t=60)[:900])

print("\n== [2] uci.so NEEDED + libuci inventory ==")
print("uci.so location:", run("ls -la %s/uci.so 2>/dev/null; ls /usr/local/lib/lua/5.4/uci.so 2>/dev/null" % GLUA, t=40)[:200])
print("uci.so NEEDED (strings):", run("strings %s/uci.so 2>/dev/null | grep -aE '^lib' | tr '\\n' ' ' | head -c 300" % GLUA, t=40)[:400])
print("island usr/lib libuci/ubox/ubus:", run("ls %s/usr/lib/ | grep -aE 'libuci|libubox|libubus' | tr '\\n' ' '" % I, t=40)[:200] or "(none in island)")
print("Beryl /usr/lib libuci/ubox/ubus:", run("ls /usr/lib/ | grep -aE 'libuci|libubox|libubus' | tr '\\n' ' '", t=40)[:250])

print("\n== [3] bridge GL uci.so into island (if it needs GL libuci that Beryl's alpine build lacks) ==")
print(run("[ -e %s/usr/lib/libuci.so ] || ln -s %s %s/usr/lib/libuci.so 2>/dev/null; "
          "ls -la %s/usr/lib/ | grep -aE 'libuci' ; "
          "echo test:; %s; %s -e \"local ok,err=pcall(require,'uci'); print('UCI2:', ok, err)\""
          % (I, I, I, I, LD, ECO) , t=60)[:700])

print("\n== [4] gl.mesh.core re-test ==")
print(run('%s; %s -e "%s local ok,err=pcall(require,\"gl.mesh.core\"); print(\"CORE:\", ok, tostring(err):sub(1,200))"' % (LD, ECO, PRE), t=60)[:500])

print("\n== [5] retry traced gl-mesh (30s) ==")
print(run("%s; timeout 30 %s -e \"\$(cat /tmp/_tr_glmesh.lua)\"; echo RC=\$?" % (LD, ECO), t=90)[:1500] or "(silent)")
print("alive after?:", run("ps | grep -a 'mtkmesh/island/usr/sbin' | grep -av grep | head -4")[:300] or "(dead)")

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-UCI (next failure point now visible, or CORE:OK -> chain start)")
