"""Traced GL entry runs: where does gl-mesh/i1905d early-exit? (island eco + island lua, LD-isolated)
[1] require matrix (ffi/uci/eco.*/gl.mesh.*) via island eco
[2] gl-mesh traced run (loadfile+pcall, os.exit hook, 40s timeout -> survive=WORKS, clean-return=early-exit w/ reason)
[3] i1905d traced run (20s)
[4] post-state: ubus objects, i1905d uci, /var/log/gl-mesh, nft i1905 tables
[5] health. Foreground only, Beryl calm."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=150, retry=1):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; '
       % (GLUA, GLUA, GLUA, GLUA))
TRACE = (PRE +
 'local _e=os.exit; os.exit=function(...) print("[TRC] os.exit "..tostring(select(1,...))) _e(...) end; '
 'for _,m in ipairs({"ffi","uci","eco","eco.ubus","eco.log","eco.sys","eco.time","eco.socket","gl.mesh.utils","gl.mesh.core","gl.mesh.onbd"}) do '
 'local ok,err=pcall(require,m); print("[TRC] require "..m.." -> "..(ok and "OK" or ("FAIL "..tostring(err):sub(1,60)))) end; '
 )

def traced(target, name, secs):
    code = TRACE + (
        'local chunk,err=loadfile("%s"); '
        'if not chunk then print("[TRC-%s] LOADFAIL %s") else '
        'local ok,err2=pcall(chunk); '
        'if ok then print("[TRC-%s] MAIN-RETURNED-CLEAN (early-exit path)") else print("[TRC-%s] MAIN-ERR: %s\\n%s") end end; '
        'print("[TRC-%s] SCRIPT-END")' % (target, name, name, name, name, 'err2', 'debug.traceback(tostring(err2))', name))
    return code

def push(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

print("== [1] push traced runners ==")
print("gl:", push("/tmp/_tr_glmesh.lua", traced(I + "/usr/sbin/gl-mesh", "GL", 40)),
      "i1905:", push("/tmp/_tr_i1905d.lua", traced(I + "/usr/sbin/i1905d", "I19", 20)))
print("devinfo:", push("/tmp/_tr_devinfo.sh", "#!/bin/sh\nexport LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib\nexec %s/usr/bin/amxrt /etc/amx/device-info/device-info.odl\n" % (I, I, I)))

print("\n== [2] GL-MESH traced (45s cap; survive-timeout=LOOPING-GOOD, SCRIPT-END=early-exit) ==")
print(run("export LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib; "
          "timeout 45 $I/usr/bin/eco -e \"$(cat /tmp/_tr_glmesh.lua)\"; echo RC=$? "
          % (I, I, I)
          .replace("$I", I).replace("I/usr/bin/eco", I + "/usr/bin/eco"), t=90)[:1600])

print("\n== [3] I1905D traced (25s cap) ==")
print(run("export LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib; "
          "timeout 25 /usr/bin/eco -e \"$(cat /tmp/_tr_i1905d.lua)\"; echo RC=$?" % (I, I), t=60)[:1400])

print("\n== [4] DEVINFO traced (15s cap) ==")
print(run("timeout 15 /opt/mtkmesh/run-devinfo.sh; echo RC=$?", t=40)[:400])

print("\n== [5] post-state ==")
print("ubus objs:", run("ubus list 2>/dev/null | grep -aiE 'gl-mesh|i1905d|amx' | tr '\\n' ' '")[:300] or "(none)")
print("uci i1905d:", run("uci show i1905d 2>/dev/null | head -6")[:300] or "(no i1905d uci)")
print("gl-mesh log:", run("ls -la /var/log/gl-mesh* 2>/dev/null; tail -8 /var/log/gl-mesh 2>/dev/null")[:400] or "(none)")
print("nft i1905:", run("nft list tables 2>/dev/null | grep -ai i1905 || echo none", t=40)[:150])
print("procs:", run("ps | grep -aE 'mtkmesh|amxrt' | grep -av grep | head -5")[:400] or "(none)")

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-TRACED (the [TRC] lines name the exact early-exit point to supply)")

