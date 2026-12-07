"""Read Beryl's onboarding controller logic (wld.lua + gl-mesh) to find the code gate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

Q = [
    ("wld.lua_loc", "find /etc/amx -name '*.lua' 2>/dev/null; echo ---; ls -la /etc/amx/wld 2>/dev/null"),
    ("wld.lua", "sed -n '1,200p' /etc/amx/wld/wld.lua 2>/dev/null"),
    ("wld_onboard_refs", "grep -nEi 'onboard|code|pin|join|accept|serial|gl-|reject|auth' /etc/amx/wld/wld.lua 2>/dev/null | head -60"),
    ("gl-mesh_strings", "strings /usr/sbin/gl-mesh 2>/dev/null | grep -nEi 'onboard|onbd|code|join|serial|accept|reject|auth|WLD|wld' | head -60"),
    ("gl-mesh_size", "ls -la /usr/sbin/gl-mesh 2>/dev/null; file /usr/sbin/gl-mesh 2>/dev/null"),
    ("i1905d_size", "ls -la /usr/sbin/i1905d /usr/bin/i1905d 2>/dev/null; file /usr/sbin/i1905d 2>/dev/null"),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s ====" % name)
    print(out[:4500] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
