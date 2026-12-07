"""Find /files deploy tree + full untruncated gl.mesh.core error; link /files; retest core + survival."""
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
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, GLUA, GLUA, GLUA))

print("== [1] island files/ tree discovery ==")
print(run("find %s -maxdepth 2 -type d | head -40" % I, t=40)[:900])
print(run("ls %s/files/ 2>/dev/null | tr '\\n' ' ' | head -c 400; echo; ls %s/files/mesh_shared/ 2>/dev/null | tr '\\n' ' ' | head -c 300" % (I, I), t=40)[:700] or "(no files/ in island)")
print("/files on Beryl:", run("ls /files 2>/dev/null | tr '\\n' ' '; echo; ls /files/mesh_shared 2>/dev/null | head -5 | tr '\\n' ' '")[:300] or "(no /files)")

print("\n== [2] FULL untruncated gl.mesh.core error (cwd=/) ==")
code = ('cd /; ' + LD + '; ' + ECO + ' -e ' + repr(PRE +
  "local ok,err=pcall(require,'gl.mesh.core'); print('CORE:',ok); if not ok then print(err) end"))
print(run(code, t=60)[:1200] or "(empty)")

print("\n== [3] link island files -> /files if present ==")
print(run("[ -d %s/files ] && { [ -e /files ] || ln -s %s/files /files; }; ls -la /files 2>/dev/null | head -3; ls /files/mesh_shared 2>/dev/null | head -5 | tr '\\n' ' '" % (I, I), t=40)[:400])

print("\n== [4] retest core from cwd=/ after /files link ==")
code2 = ('cd /; ' + LD + '; ' + ECO + ' -e ' + repr(PRE +
  "local ok,err=pcall(require,'gl.mesh.core'); print('CORE:',ok); if not ok then print(err) end"))
print(run(code2, t=60)[:800] or "(empty)")

print("\n== [5] gl-mesh 45s survival + i1905d 30s survival ==")
print("GLMESH:", run("cd /; %s; timeout 45 %s -e \"%s\" >/dev/null 2>&1; echo RC=$?" % (LD, ECO, "local o,e=pcall(dofile,'%s/usr/sbin/gl-mesh'); print(e or 'LOOP-RUNNING')" % I), t=100)[:300])
print("I1905D:", run("cd /; %s; timeout 30 %s -e \"%s\" >/dev/null 2>&1; echo RC=$?" % (LD, ECO, "local o,e=pcall(dofile,'%s/usr/sbin/i1905d'); print(e or 'LOOP-RUNNING')" % I), t=80)[:300])

print("\n== [6] post-state + health ==")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -12", t=40)[:500])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-FILES (CORE:true + RC=124x = chain start; else error names next gap)")

