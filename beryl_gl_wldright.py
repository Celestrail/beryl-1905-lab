"""Get WLD/com up under the CORRECT host (amxrt, not eco); read the authoritative vendor init script;
stop the amx-cli CPU mess. 195 stays L2-blocked. READ-heavy; short foreground only; Beryl calm.
[0] kill ALL stuck amx-cli orphans (the load-13 source); confirm load drops; STOP calling amx-cli in fg
[1] FULL island etc/init.d/gl-mesh + gl_util.sh: the authoritative gl-wld start command + env + deps
[2] does the OPEN BASE ship its OWN AMX backend modules already? (route-to-existing) + where amxrt searches
[3] UCI prplmesh + gl-mesh (enabled/mode); hostapd control-socket inventory (/var/run/hostapd)
[4] WLD under amxrt: foreground `amxrt <wld-odl-dir>` 20s (real RC + output) -> does it STAY up + publish object?
    + pure-Lua trace (no python import) of the exact exit point if it still bails
[5] if WLD up: ubus X_PRPLWARE object count + gl-mesh WiFiController sub-err delta + get_topology/initialized
[6] crash guard + health (load back down)"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"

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

print("== [0] kill stuck amx-cli orphans (the CPU load source) ==")
print("before load:", run("cat /proc/loadavg", t=20)[:40])
print(run("n=0; for p in $(ps | grep -a 'amx-cli' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; n=$((n+1)); done; "
          "echo killed-amxcli=$n; sleep 3; echo after:; ps | grep -a 'amx-cli' | grep -av grep | wc -l; cat /proc/loadavg", t=60)[:400])

print("\n== [1] FULL island init.d/gl-mesh + gl_util.sh (authoritative gl-wld start) ==")
print("init.d/gl-mesh FULL:", run("cat %s/etc/init.d/gl-mesh 2>/dev/null" % I, t=40)[:3500])
print("gl_util.sh (gl-wld / wld / amxrt / hostapd bits):",
      run("f=$(find %s /lib -name 'gl_util.sh' 2>/dev/null | head -1); echo FILE=$f; grep -aniE 'wld|amxrt|hostapd|run-wld|gl-wld|wifi|com|component' $f 2>/dev/null | head -30" % I, t=40)[:1500])
print("island run-wld.sh as I have it:", run("cat /opt/mtkmesh/run-wld.sh 2>/dev/null", t=30)[:400])

print("\n== [2] open-base AMX backend modules? + amxrt module search path ==")
print("base /usr/lib amx modules:", run("ls /usr/lib/amx/modules/ /usr/lib/amx/ 2>/dev/null | head; echo --; ls /usr/lib/ | grep -aiE 'amx|dmext|dmproxy' | head", t=40)[:500])
print("amxrt module-dir hints:", run("strings %s/usr/bin/amxrt 2>/dev/null | grep -aiE 'modules|mod-|MODULE|/usr/lib/amx|MODULES_DIR|backend' | sort -u | head -15; "
      "echo --env--; strings %s/usr/bin/amxrt 2>/dev/null | grep -aoE 'AMX_[A-Z_]+' | sort -u | head" % (I, I), t=40)[:700])
print("shipped module locations:", run("ls -la /usr/lib/amx/modules/ /usr/bin/mods/amxb/ /usr/bin/mods/usp/ 2>/dev/null | head -20", t=30)[:600])

print("\n== [3] UCI prplmesh/gl-mesh + hostapd control sockets ==")
print("uci prplmesh:", run("uci show prplmesh 2>/dev/null | head -15 || echo no-prplmesh-uci", t=30)[:500])
print("uci gl-mesh base:", run("uci show gl-mesh 2>/dev/null | grep -aiE 'enabled|mode|onboard|config' | head -15 || echo no-gl-mesh-uci", t=30)[:500])
print("hostapd control sockets:", run("ls -la /var/run/hostapd/ 2>/dev/null | head -20 || echo no-/var/run/hostapd; "
      "echo --ubus-hostapd--; ubus list 2>/dev/null | grep -ai hostapd | tr '\\n' ' '; echo", t=30)[:700])

print("\n== [4] WLD under amxrt (the CORRECT host) ==")
# try dir form then single-odl form; capture real RC + whether the object publishes
print("amxrt wld (dir, 18s):", run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; "
      "(timeout 18 %s/usr/bin/amxrt /etc/amx/wld >/tmp/_wldamx.out 2>&1; echo AMXWLD-RC=$? >/tmp/_wldamx.rc); cat /tmp/_wldamx.rc; "
      "head -30 /tmp/_wldamx.out; echo --obj-now--; ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'" % (FULLLD, I), t=80)[:1600])
# pure-Lua trace of wld entry under amxrt host context: where does it exit?
TR = '''local GLUA="/opt/mtkmesh/island/usr/local/lib/lua/5.4"
package.path = GLUA.."/?.lua;"..GLUA.."/?/init.lua;"..package.path
package.cpath = GLUA.."/?.so;"..GLUA.."/?/init.so;"..package.cpath
local ok,e = pcall(dofile, "/etc/amx/wld/wld.lua")
print("[WLD-TRACE] dofile:", ok, ok and "CLEAN-RETURN(likely event-loop or guard-exit)" or ("ERR:" .. tostring(e):sub(1,300)))
'''
print("lua-trace rc=", cat("/tmp/_wldtrace.lua", TR))
print("amxrt wld.lua (18s):", run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; "
      "(timeout 18 %s/usr/bin/amxrt /etc/amx/wld/wld.lua >/tmp/_wldeco.out 2>&1; echo RC=$? >/tmp/_wldeco.rc); cat /tmp/_wldeco.rc; "
      "head -30 /tmp/_wldeco.out" % (FULLLD, I), t=80)[:1200])

print("\n== [5] if WLD came up: object + gl-mesh resolution ==")
print("X_PRPLWARE objects:", run("ubus list 2>/dev/null | grep -aiE 'X_PRPLWARE' | tr '\\n' ' '; echo; "
      "echo count=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE')", t=40)[:500])
b1 = int((run("tail -500 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print(run("sleep 30", t=50)[:40])
b2 = int((run("tail -500 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("gl-mesh sub-errs tail-500: %s -> %s (%s)" % (b1, b2, "FROZEN-RESOLVED" if b2 <= b1 else "still-growing"))
st = run("ubus call gl-mesh status 2>&1 | head -40", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd:", re.search(r'"code"\s*:\s*"(\d+)"', st or "").group(1) if re.search(r'"code"\s*:\s*"(\d+)"', st or "") else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -20", t=60)[:600])

print("\n== [6] crash guard + health ==")
ba = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", ba, "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print("i1905d alive:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo DEAD", t=20)[:150])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56; echo amxcli-left=$(ps | grep -ac amx-cli)", t=30)[:240])
print("\nDONE-WLDRIGHT (WLD under amxrt staying up + X_PRPLWARE object + gl-mesh subs frozen + initialized = JOIN WINDOW; else trace names the exact guard)")

