"""Corrected WLD exit-point trace + radio/hostapd/AMX mapping. READ-only; short foreground; Beryl calm; 195 L2-blocked.
[0] clean any amx-cli orphans
[1] CORRECTED wld.lua trace (valid Lua): where/why does it early-exit? (25s; RC=124=event-loop would mean it stays)
[2] WLD ODL radio->hostapd mapping vs live hostapd ifaces/sockets (the likely guard)
[3] AMX DM/ubus backend serving? (ubus list, NOT hanging amx-cli) + device-info amxrt health
[4] hostapd per-iface 'state'/iflist (does wld see radios 'up'?)
[5] gl-mesh + i1905d liveness + crash guard + health
=> names WLD's exact guard; if hostapd-radio-mapping, that's the one open-base gap to bridge (or WLD bypass)."""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
GLUA = I + "/usr/local/lib/lua/5.4"; NAT = "/usr/local/lib/lua/5.4"; ECO = I + "/usr/bin/eco"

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

print("== [0] clean amx-cli orphans ==")
print(run("n=0; for p in $(ps | grep -a 'amx-cli' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; n=$((n+1)); done; "
          "echo killed=$n; cat /proc/loadavg", t=60)[:200])

print("\n== [1] CORRECTED wld.lua trace (valid Lua, exit-point + reason) ==")
TR = '''local GLUA="/opt/mtkmesh/island/usr/local/lib/lua/5.4"; local NAT="/usr/local/lib/lua/5.4"
package.path = GLUA.."/?.lua;"..GLUA.."/?/init.lua;"..NAT.."/?.lua;"..NAT.."/?/init.lua;"..package.path
package.cpath = GLUA.."/?.so;"..GLUA.."/?/init.so;"..NAT.."/?.so;"..NAT.."/?/init.so;"..package.cpath
local _exit = os.exit
os.exit = function(a,b) print("[WLD-X] os.exit(" .. tostring(a) .. ")") ; _exit(a or 0) end
print("[WLD-X] preload-ok")
local chunk, le = loadfile("/etc/amx/wld/wld.lua")
if not chunk then print("[WLD-X] loadfile-FAIL:", le) os.exit(3) end
local ok, err = pcall(chunk)
if ok then print("[WLD-X] main-returned-clean (guard-early-exit, no event loop)")
else print("[WLD-X] main-err:", tostring(err):sub(1,600)) end
print("[WLD-X] script-end")
'''
print("trace rc=", cat("/tmp/_wldtr.lua", TR))
print(run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; "
          "(timeout 25 %s /tmp/_wldtr.lua 2>&1; echo WLD-RC=$?)" % (FULLLD, ECO), t=90)[:1600] or "(silent)")
# If it's the event-loop case (survives 25s -> RC=124), also capture whether it printed 'server started'/object
print("if survived, tail wld log:", run("tail -15 /var/log/gl-wld.log 2>/dev/null || echo (no wld log; trace shows event-loop)", t=30)[:500])

print("\n== [2] WLD ODL radio->hostapd mapping vs live ==")
print("ODL radio/iface names:", run("grep -aoE \"'[a-z0-9]+-ap[0-9]+'|wlan[0-9]|rax[0-9]|wl[0-9]-ap[0-9]\" /etc/amx/wld/*.odl 2>/dev/null | sort | uniq -c | head -20", t=40)[:400])
print("hostapd ifaces/sockets:", run("for i in $(ls /var/run/hostapd/ 2>/dev/null); do echo -n \"$i->\"; readlink -f /var/run/hostapd/$i 2>/dev/null | xargs -r basename; done | tr '\\n' ' '; echo; "
      "ubus call hostapd.wlan0 info >/dev/null 2>&1 && echo wlan0-obj-UP || echo wlan0-obj-down; "
      "ubus call hostapd.rax3 info >/dev/null 2>&1 && echo rax3-obj-UP || echo rax3-obj-down", t=40)[:400])
print("wifi UCI (ifaces wld manages):", run("uci show wireless 2>/dev/null | grep -aiE 'wifi-device|mode=|disabled' | head -15 || echo no-wireless-uci", t=30)[:600])

print("\n== [3] AMX DM/ubus backend serving? (ubus list, not amx-cli) ==")
print("ubus amx/dm objects:", run("ubus list 2>/dev/null | grep -aiE 'amx|dm|prplware|device.info' | tr '\\n' ' '; echo; "
      "echo count-amx=$(ubus list 2>/dev/null | grep -aic 'amx'); count-prpl=$(ubus list 2>/dev/null | grep -aic 'prplware')", t=40)[:400])
print("device-info amxrt health:", run("ps | grep -a 'amxrt /etc/amx/device-info' | grep -av grep | head -2 || echo DEAD; "
      "tail -6 /var/log/gl-devinfo.log 2>/dev/null", t=30)[:400])

print("\n== [4] hostapd per-iface state (does wld see radios up?) ==")
print(run("for o in hostapd.wlan0 hostapd.wlan1 hostapd.rax3; do echo -n \"$o: \"; ubus call $o info 2>/dev/null | head -c 120; echo; done", t=40)[:700])

print("\n== [5] liveness + crash guard + health ==")
print("i1905d:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo DEAD", t=20)[:120])
print("gl-mesh:", run("ps | grep -a 'boot_glmesh' | grep -av grep | head -1 || echo DEAD", t=20)[:120])
print("i1905d RX (195?):", run("grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null || echo 0", t=20)[:30])
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=20) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=20)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=20)[:200])
print("\nDONE-WLDTRACE3 (exit-point named: guard=? / hostapd-radio-mapping gap / AMX-DM-not-serving -> the single bridge to satisfy, then WLD stays up -> gl-mesh initialized -> 195 join)")

