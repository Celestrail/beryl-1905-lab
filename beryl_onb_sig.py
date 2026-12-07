import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=50):
    rc,out,err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:200])
    print()

run("[1] set_onboard_code signature (what params it wants)",
    "grep -rn 'set_onboard_code' /usr/local/lib/lua/5.4/gl/mesh/ /usr/lib/lua/gl/ /usr/lib/lua/gl/mesh/ 2>/dev/null | head; "
    "echo '--- context ---'; grep -rn -B3 -A12 'function.*set_onboard_code' /usr/local/lib/lua/5.4/gl/mesh/*.lua /usr/lib/lua/gl/mesh/*.lua 2>/dev/null | head -40")

run("[2] onbd scan search trigger (what flips onbd_scan_status to searching)",
    "grep -rnEi 'onbd_scan|start.*onbd|onbd.*start|start_scan|onboard_scan|do_search|AP_AUTOCONFIG' /usr/local/lib/lua/5.4/gl/mesh/*.lua /usr/lib/lua/gl/mesh/*.lua 2>/dev/null | grep -viE 'i1905.lua|multiap.lua' | head -30")

run("[3] the mesh ubus method map (real names) via gl-mesh object descriptor",
    "for m in $(strings /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | grep -aoE '\"[a-z_]+\"' | sort -u | head -60); do :; done; "
    "grep -rhoE \"'[a-z_]*(onboard|onbd|search|scan|wps|confirm|join|new_join)[a-z_]*'\" /usr/local/lib/lua/5.4/gl/mesh/*.lua /usr/lib/lua/gl/mesh/*.lua 2>/dev/null | sort -u | head -40")

run("[4] where new_join_confirmed is read + what it gates",
    "grep -rn 'new_join_confirmed' /usr/local/lib/lua/5.4/gl/mesh/ /usr/lib/lua/gl/ /etc/init.d/gl-mesh 2>/dev/null | head")

run("[5] gl-mesh init.d: which ubus methods it registers",
    "grep -anE 'method|register|add|onboard|onbd|search|scan|wps' /etc/init.d/gl-mesh 2>/dev/null | head -30")
b.close()
print("DONE")
