"""Read Beryl's gl-mesh + i1905d method surface & current factory-mac whitelist, so the arm script writes to the right writers."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

def run(name, cmd, t=30):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

run("gl-mesh ubus methods", "ubus call gl-mesh __list__ 2>&1 | head -80")
run("i1905d ubus service", "ubus list 2>/dev/null | grep -iE 'i1905|mesh|onbd|wps'")
run("i1905d ubus methods", "ubus call i1905d __list__ 2>&1 | head -40")
run("i1905d ctl tools", "ls -1 /usr/sbin/ | grep -iE 'i1905|mesh|onb'; ls -1 /usr/bin/ | grep -iE 'i1905|mesh|onb'")
# factory encrypted_macs - read via the gl lua module if exposed through ubus, else dump the on-disk store
run("factory_macs via gl-mesh", "ubus call gl-mesh get_factory_macs 2>&1 | head -20")
# where does lfactory store encrypted macs? find the data file
run("encrypted_macs store file", "strings /usr/lib/lua/lfactory.so 2>/dev/null | grep -iE '\\.dat|\\.bin|/etc|/tmp|gl_' | head -20")
run("i1905d ingress_frame_allowed context", "strings /usr/sbin/i1905d | grep -B2 -A2 'ingress_frame_allowed' | head -20")
run("i1905d.conf / i1905d config", "cat /etc/i1905d.conf 2>/dev/null; ls -la /etc/i1905d* 2>/dev/null; cat /etc/config/i1905d 2>/dev/null")
b.close()
print("DONE")
