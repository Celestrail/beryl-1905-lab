"""Read-only: locate Beryl's EasyMesh onboarding/validation code."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

FILES = [
    ("i1905d.lua", "cat /files/mesh_shared/i1905d.lua 2>/dev/null"),
    ("mesh_shared_dir", "ls -la /files/mesh_shared 2>/dev/null; ls -la /usr/lib/lua 2>/dev/null | head"),
    ("gl_mesh_init", "cat /etc/init.d/gl-mesh 2>/dev/null"),
    ("acl_prplmesh", "cat /etc/acl/admin/prplmesh.json 2>/dev/null; echo ROM; cat /rom/etc/acl/admin/prplmesh.json 2>/dev/null"),
    ("onboard_strings_full", "strings /usr/sbin/i1905d 2>/dev/null | grep -Ei 'onboard|code|pin|regis|allow|reject|accept|auth|WPS|WSC|serial|M1|M3|provision' | head -80"),
    ("gl_mesh_ubus", "strings /usr/sbin/gl-mesh 2>/dev/null | grep -Ei 'onboard|onbd|code|join|add|accept|serial' | head -40"),
]
for name, cmd in FILES:
    rc, out, err = b.run(cmd, timeout=30)
    print("==== %s ====" % name)
    print(out[:5000] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:300])
    print()

b.close()
