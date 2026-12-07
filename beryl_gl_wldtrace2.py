"""Name wld.lua's exact early-exit point + verify its dep chain loads under island eco (READ-only).
[0] clean amx-cli orphans + dup amxrt; keep i1905d/devinfo-amxrt/gl-mesh
[1] island eco require-matrix: eco, eco.ubus, lamx, uci, iwinfo, gl.mesh.wld-vendor, gl.mesh.backend-wpa, gl.mesh.utils
[2] TRACE wld.lua: dofile+pcall, hook os.exit/os.exitf/eco.exit, print exit point, 25s (RC=124 = event-loop)
[3] strings wld.lua: guard conditions (uci enabled / prplmesh / backend select / wifi present)
[4] confirm /opt/prplmesh ODLs present (wld ODL deps) + PRPLMESH_DIR
[5] health + keep 195 blocked
READ-mostly; short foreground; Beryl calm."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
GLUA = I + "/usr/local/lib/lua/5.4"; NAT = "/usr/local/lib/lua/5.4"
ECO = I + "/usr/bin/eco"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

def cat(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, NAT, GLUA, NAT))

print("== [0] clean orphans ==")
print(run("n=0; for p in $(ps | grep -a 'amx-cli' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; n=$((n+1)); done; "
          "echo killed=$n; amxtmp=$(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}' | head -1); "
          "for p in $(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}'); do [ \"$p\" != \"$amxtmp\" ] && kill -9 $p 2>/dev/null; done; "
          "echo keep-amxrt=$amxtmp; sleep 1; cat /proc/loadavg; "
          "echo --keep--; ps | grep -aE 'boot_i1905d|boot_glmesh|island/usr/bin/amxrt' | grep -av grep | head -5", t=60)[:700])

print("\n== [1] island-eco require matrix (wld deps) ==")
REQ = PRE + """
local mods = {"eco","eco.ubus","eco.log","eco.file","eco.sys","eco.time","lamx","uci","iwinfo","gl.mesh.wld-vendor","gl.mesh.backend-wpa","gl.mesh.backend-mtkwifi","gl.mesh.utils","gl.mesh.core"}
for _,m in ipairs(mods) do local ok,e = pcall(require, m); print(m, "->", ok, (ok and "OK" or tostring(e):sub(1,90))) end
print("REQ-DONE")
"""
print("rc=", cat("/tmp/_wldreq.lua", REQ))
print(run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; %s /tmp/_wldreq.lua 2>&1 | head -30" % (FULLLD, ECO), t=90)[:1500] or "(silent)")

print("\n== [2] TRACE wld.lua exact exit point (25s; RC=124=event-loop) ==")
TR = '''local GLUA="/opt/mtkmesh/island/usr/local/lib/lua/5.4"; local NAT="/usr/local/lib/lua/5.4"
package.path = GLUA.."/?.lua;"..GLUA.."/?/init.lua;"..NAT.."/?.lua;"..NAT.."/?/init.lua;"..package.path
package.cpath = GLUA.."/?.so;"..GLUA.."/?/init.so;"..NAT.."/?.so;"..NAT.."/?/init.so;"..package.cpath
local _exit=os.exit; os.exit=function(a,b) print("[WLD-TRAC] os.exit("..tostring(a)..") called"); _exit(a or 0) end
local _exitf=os.exitf; if _exitf then os.exitf=function(f,...) print("[WLD-TRAC] os.exitf called"); _exitf(f,...) end
print("[WLD-TRAC] preload-ok")
local chunk,e = loadfile("/etc/amx/wld/wld.lua")
if not chunk then print("[WLD-TRAC] loadfile-FAIL:", e) os.exit(2) end
local ok,err = pcall(chunk)
if ok then print("[WLD-TRAC] main-returned-clean") else print("[WLD-TRAC] main-err:", tostring(err):sub(1,500)) end
print("[WLD-TRAC] script-end")
'''
print("rc=", cat("/tmp/_wldtr.lua", TR))
print(run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; (timeout 25 %s /tmp/_wldtr.lua 2>&1; echo WLD-RC=$?)" % (FULLLD, ECO), t=90)[:1800] or "(silent)")

print("\n== [3] wld.lua guard strings (exit conditions) ==")
print(run("strings /etc/amx/wld/wld.lua 2>/dev/null | grep -aiE 'enabled|not enabled|disabled|exit|no wifi|no radio|backend|prplmesh|return|guard|skip' | sort -u | head -30", t=40)[:1200])

print("\n== [4] /opt/prplmesh ODL + PRPLMESH_DIR ==")
print(run("ls /opt/prplmesh/ 2>/dev/null | head; echo --wld-odl-deps--; find /opt/prplmesh /etc/amx -name '*.odl' 2>/dev/null | grep -aiE 'wld|wifi|radio|ssid' | head; "
          "echo --com-odl--; find /opt/prplmesh -path '*com*' -name '*.odl' 2>/dev/null | head", t=40)[:700])

print("\n== [5] health + 195 block ==")
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56; echo amxcli=$(ps | grep -ac amx-cli); echo i19=$(ps | grep -ac 'boot_i1905d'); echo gl=$(ps | grep -ac 'boot_glmesh')", t=30)[:300])
print("gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:60])
print("\nDONE-WLDTRACE2 (wld require-matrix + exact exit point named -> the single dep/guard to satisfy; then WLD stays up -> WiFiController object -> gl-mesh initialized)")

