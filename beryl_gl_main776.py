"""beryl_gl_main776.py - READ-ONLY. Name the exact RPC gl-mesh main.lua:776 waits on.
 [1] find which island module carries 'recv fail' + surrounding API strings
 [2] what ubus object/method the main loop calls during init (i1905d? hostapd? amx get_dm paths)
 [3] i1905d ubus object methods + manual call of each (short timeouts) - which hangs?
 [4] gl-mesh current log tail (anything after 09:36:26?)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

I = "/opt/mtkmesh/island"
b = BerylSSH()
def R(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

print("== [1] which module has 'recv fail' ==")
print(R("grep -rl 'recv fail' " + I + "/usr/local/lib/lua/5.4/gl/ 2>/dev/null; "
        "grep -c 'recv fail' " + I + "/usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | grep -v ':0'", t=60)[0])
print(R("for f in $(grep -rl 'recv fail' " + I + "/usr/local/lib/lua/5.4/gl/ 2>/dev/null | head -3); do "
        "echo === $f; strings -a \"$f\" 2>/dev/null | grep -aiB2 -A8 'recv fail' | head -40; done", t=60)[0])

print("\n== [2] init-path API strings (ubus objects/methods the main loop touches) ==")
print(R("strings -a " + I + "/usr/sbin/gl-mesh 2>/dev/null | grep -aE 'ubus|i1905d|main|recv' | head -20; "
        "echo ---core-module-strings---; "
        "strings -a " + I + "/usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null | grep -aE 'i1905d|get_topology|topology|add_node|recv|timeout|main' | head -20", t=60)[0])

print("\n== [3] i1905d ubus object: methods + manual calls (10s timeout each) ==")
out,_ = R("ubus call i1905d status 2>&1 | head -12; echo rc=$?", t=40)
print("i1905d status:", out)
for m in ("get_link_metrics","get_topology","add_node","get_state","status","ping"):
    out,_ = R("timeout 12 ubus call i1905d " + m + " '{}' 2>&1 | head -4", t=30)
    print("i1905d %s -> %s" % (m, out.strip().replace("\n"," ")[:160]))

print("\n== [4] gl-mesh log: anything after the 09:36:26 recv-fails? ==")
gl = R("ps | grep -a 'boot_glmesh' | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)[0]
print("gl pids:", gl.strip())
print(R("tail -20 /var/log/gl-mesh", t=40)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'); cat /proc/loadavg", t=40)[0])
print("\nDONE-MAIN776 (names the hanging RPC -> single bridge fix, or confirms gl-mesh idle-and-fine)")
b.close()
