"""Safe dedupe of GL mesh daemons + PRECISE recon of the missing WLD/com prplware object provider.
NO radio changes (I'm on Beryl's own uplink; a radio rebind = total access loss). READ-mostly.
[0] file-based killer (bracket pattern boot_[gi] -> boot_glmesh/boot_i1905d; can't self-match)
[1] locate prplware C++ daemons: WLD/com/pcm/agent/controller/fronthail/amxrt on Beryl island+system
[2] amxrt state + how the whole chain is meant to start (init.d/gl-mesh, /etc/amx, amx-cli)
[3] wld ODL radio naming vs open-line hostapd objects (the bind gap)
[4] does gl-mesh spawn the prplware children itself, or expect them running? (lua spawn markers)
[5] confirm 195 still L2-blocked (crash guard) + health
=> names the exact missing daemon + ODL radio fix for a surgical next-turn start."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
I = "/opt/mtkmesh/island"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def cat(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

KILL = """#!/bin/sh
# self-safe: 'boot_[gi]' matches boot_glmesh + boot_i1905d but NOT its own literal 'boot_[gi]'
for p in $(ps | grep -aE 'boot_[gi]' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done
sleep 1
echo --left--; ps | grep -aE 'boot_[gi]' | grep -av grep || echo NONE-LEFT
"""
print("== [0] safe dedupe of all GL mesh/i1905d instances ==")
print("killer rc=", cat("/tmp/_killgl.sh", KILL))
print(run("sh /tmp/_killgl.sh", t=60)[:400])

print("\n== [1] locate prplware C++ daemons (WLD/com/pcm/agent/controller/fronthail/amxrt) ==")
print(run("find " + I + " /usr/bin /usr/sbin /opt -maxdepth 4 \\( -name 'com' -o -name 'wld' -o -name 'pcm' -o -name 'wireless*' -o -name 'agent' -o -name 'controller' -o -name 'fronthaul' -o -name 'beerocks*' -o -name 'amxrt' -o -name 'amxb*' -o -name 'amx-cli' \\) 2>/dev/null | head -40", t=90)[:1500])
print("island opt/prplmesh tree:", run("find " + I + "/opt/prplmesh -maxdepth 3 2>/dev/null | head -40", t=60)[:1200])
print("island bin/ + sbin/ (amx daemons):", run("ls -la " + I + "/bin/ " + I + "/usr/bin/ 2>/dev/null | grep -aiE 'amx|com|wld|pcm|prpl' | head -20", t=40)[:700])

print("\n== [2] amxrt state + intended startup chain ==")
print("amx procs now:", run("ps | grep -aiE 'amxrt|prplware|/com|/wld|/pcm' | grep -av grep | head -6 || echo none", t=30)[:400])
print("init.d/gl-mesh head:", run("cat /etc/init.d/gl-mesh 2>/dev/null | head -50", t=40)[:1500])
print("init.d/prplmesh head:", run("cat /etc/init.d/prplmesh 2>/dev/null | head -40", t=40)[:1200])
print("/etc/amx tree:", run("find /etc/amx -maxdepth 2 2>/dev/null | head -40", t=40)[:700])
print("amx-cli status:", run("LD_LIBRARY_PATH=" + I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib amx-cli -s status 2>&1 | head -12 || echo amx-cli-fail", t=60)[:800])

print("\n== [3] WLD ODL radio naming vs open-line hostapd objects (bind gap) ==")
print("hostapd ubus objects:", run("ubus list 2>/dev/null | grep -ai hostapd | tr '\\n' ' '", t=40)[:300])
print("wld ODL radio/iface references:", run("grep -rahoE 'ra[0-9]|rax[0-9]|wlan[0-9]|Radio[0-9]|Hostapd|hostapd' /etc/amx/wld/ 2>/dev/null | sort | uniq -c | head -20", t=40)[:500])
print("wld ODL device mapping lines:", run("grep -raniE 'interface|device|hostapd|wlan|radio' /etc/amx/wld/wld.odl /etc/amx/wld/wld_radio.odl 2>/dev/null | head -20", t=40)[:1200])

print("\n== [4] does gl-mesh spawn prplware children, or expect them running? ==")
print("gl-mesh lua spawn/launch markers:", run("grep -rniE 'spawn|launch|exec |system\\(|posix|amxrt|/com|/wld|/pcm|prplware' " + I + "/usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | grep -aiE 'spawn|launch|amxrt|/com|/wld|/pcm|prplware' | head -25", t=40)[:1400])
print("gl-mesh entry strings (spawns?):", run("strings " + I + "/usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'amxrt|prplware|/com|/wld|spawn|launch' | sort -u | head -15", t=40)[:600])

print("\n== [5] 195 crash-guard + health ==")
print("gl_195block:", run("/usr/sbin/nft.real list tables 2>/dev/null | grep -a gl_195block || echo NOT-BLOCKED (re-block)", t=30)[:120])
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-RECON2 (deduped + exact WLD/com binary path + ODL radio gap named -> next turn: surgical start / ODL bind fix)")

