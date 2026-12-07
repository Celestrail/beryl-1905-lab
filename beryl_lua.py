"""Read-only: read Beryl's plain-Lua GL.iNet mesh source to find the onboarding-code gate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
Q = [
    ("list_mesh_lua", "find /rom/usr /rom/usr/local /etc -path '*gl/mesh*' -name '*.lua' 2>/dev/null | grep -v '^/rom/usr/lib/lua' | sort"),
    # Which files mention onboarding / join / code / accept
    ("grep_onboard", "grep -rlniE 'onboard|join_code|pan_|pan_id|accept|enroll|code' /rom/usr/local/lib/lua/5.4/gl /rom/usr/lib/lua/gl 2>/dev/null"),
    # The preconfig file likely seeds the controller's accepted-code list
    ("mesh_preconfig", "cat /rom/usr/local/lib/lua/5.4/gl/mesh_preconfig.lua 2>/dev/null"),
    ("cloud_mesh", "sed -n '1,150p' /rom/usr/local/lib/lua/5.4/cloud/mesh.lua 2>/dev/null"),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:4000] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
