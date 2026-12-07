import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=40):
    rc,out,err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:200])
    print()

run("[1] where is eco (lua module / .so)?",
    "find /usr -iname 'eco*' 2>/dev/null | grep -viE 'eco2|ecosystem' | head -20; "
    "echo '--- eco as a lua dir? ---'; ls -la /usr/local/lib/lua/5.4/eco* /usr/lib/lua/eco* /usr/lib/lua/5.4/eco* 2>/dev/null | head")
run("[2] how gl-mesh sets up the lua env (init script) - the package.path/cpath",
    "grep -anE 'lua|eco|LUA_|package\\.|cpath|preload' /etc/init.d/gl-mesh 2>/dev/null | head -25")
run("[3] eco.so / eco runtime binary (the eco that runs gl-mesh)",
    "file /usr/bin/eco 2>/dev/null; ls -la /usr/bin/eco /usr/local/bin/eco 2>/dev/null; "
    "find / -iname 'eco.so' 2>/dev/null | head; find / -iname 'eco' -type f 2>/dev/null | head")
b.close()
print("DONE")
