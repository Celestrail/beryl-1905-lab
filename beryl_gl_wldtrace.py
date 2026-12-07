"""Cleanup zombies + trace WLD's clean-exit reason; re-stabilize gl-mesh; confirm i1905d->radio wiring.
[0] kill orphan amx-cli / zombie probes / duplicate amxrt (keep i1905d + devinfo-amxrt)
[1] wld.lua source audit: guards/exit paths
[2] wld.lua TRACE (pcall+dofile+exit hooks+sentinel, 25s): where does it die?
[3] wld ODL radio naming vs live hostapd objects (bind gap check)
[4] restart gl-mesh single; 40s: stable? sub-err growth? status/onbd_code
[5] i1905d interface wiring (wpa/ra ifaces it opened) + RX check
[6] crash guard + health + load (zombie count gone)"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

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

FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"

print("== [0] zombie cleanup (amx-cli orphans, dup amxrt) ==")
print(run("pkill -9 -f 'amx-cli' 2>/dev/null; sleep 1; "
          "amxtmp=$(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}' | head -1); echo keep-amxrt=$amxtmp; "
          "for p in $(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}'); do [ \"$p\" != \"$amxtmp\" ] && kill -9 $p 2>/dev/null; done; "
          "sleep 1; echo --ps--; ps | grep -aE 'amx-cli|amxrt|boot_i1905d|boot_glmesh|eco /opt/mtkmesh' | grep -av grep | head -10", t=60)[:900])
print("load:", run("cat /proc/loadavg", t=20)[:60])

print("\n== [1] wld.lua source audit ==")
print("wld.lua size/head:", run("wc -c /etc/amx/wld/wld.lua; head -40 /etc/amx/wld/wld.lua", t=30)[:1400])
print("guards:", run("grep -anE 'os.exit|return|fail|error\\(|hostapd|enabled|uci' /etc/amx/wld/wld.lua | head -25", t=30)[:1200])

print("\n== [2] wld.lua TRACE (25s) ==")
TR = '''import os as _os
local GLUA="/opt/mtkmesh/island/usr/local/lib/lua/5.4"
package.path = GLUA.."/?.lua;"..GLUA.."/?/init.lua;"..package.path
package.cpath = GLUA.."/?.so;"..GLUA.."/?/init.so;"..package.cpath
print("[W-TRC] preloaded")
local ok2,e2 = pcall(dofile, "/etc/amx/wld/wld.lua")
if ok2 then print("[W-TRC] MAIN-RETURNED-CLEAN") else print("[W-TRC] MAIN-ERR:", tostring(e2):sub(1,600)) end
print("[W-TRC] SCRIPT-END")
'''
print("trace rc=", cat("/tmp/_wldtrace.lua", TR))
print(run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; (timeout 25 /opt/mtkmesh/island/usr/bin/eco /tmp/_wldtrace.lua >/tmp/_wldt.out 2>&1; echo WLT-RC=$? >/tmp/_wldt.rc); cat /tmp/_wldt.rc; cat /tmp/_wldt.out | head -40" % FULLLD, t=90)[:2000])

print("\n== [3] ODL radio naming vs live hostapd ==")
print(run("grep -aoE 'Hostapd[0-9a-z._]*|wlan[0-9a-z._]*|ra[0-9a-z]*|Radio[0-9]*' /etc/amx/wld/wld_radio.odl /etc/amx/wld/wld_accesspoint.odl /etc/amx/wld/wld.odl 2>/dev/null | sort -u | head -20; "
          "echo --hostapd--; ubus list | grep -ai hostapd | tr '\\n' ' '; echo; "
          "for i in hostapd.rax3 hostapd.wlan0 hostapd.wlan1; do echo -n \"$i: \"; ubus call $i info >/dev/null 2>&1 && echo UP || echo down; done", t=40)[:800])

print("\n== [4] restart gl-mesh single; 40s stability ==")
print(run("for p in $(ps | grep -a 'boot_glmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 40; "
          "echo --ps--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD-AGAIN; "
          "echo --last30--; tail -30 /var/log/gl-mesh | grep -aE 'err|info' | tail -12", t=150)[:1600])
st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -20", t=60)[:500])

print("\n== [5] i1905d wiring ==")
print("i1905d alive:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -2 || echo I19-DEAD", t=30)[:200])
print("i1905d recent RX (any foreign?):", run("grep -a 'RX' /var/log/i1905d.log 2>/dev/null | tail -5; grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null || echo 0", t=30)[:500])
print("i1905d opened ifaces:", run("ip link | grep -aiE 'i1905|ieee|mlx' | head; ls /sys/class/net/ | tr '\\n' ' '", t=30)[:300])

print("\n== [6] crash guard + health ==")
ba = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", ba, "(was 1; expect 1 unless gl-mesh re-crashes)")
print("gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-CLEANUP-TRACE (wld trace names the guard; gl-mesh stable; i1905d RX = next decision: patch wld guard OR route adoption via i1905d-only + open prplmesh)")

