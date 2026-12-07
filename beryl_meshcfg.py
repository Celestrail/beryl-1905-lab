"""Read Beryl's mesh config files and i1905d strings for onboarding code logic."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
cmds = {
    "prplmesh_cfg": "cat /etc/config/prplmesh 2>/dev/null",
    "gl_mesh_cfg":  "cat /etc/config/gl-mesh 2>/dev/null",
    "prplmesh_overlay": "cat /overlay/upper/etc/config/prplmesh 2>/dev/null",
    "i1905d_strings": "strings /usr/sbin/i1905d 2>/dev/null | grep -Ei 'onboard|code|regis|wps|1905|easymesh|ALCL|serial|allow|reject|accept|auth' | head -60",
    "i1905d_full_strings": "strings /usr/sbin/i1905d 2>/dev/null | wc -l",
    "i1905d_size": "ls -la /usr/sbin/i1905d /opt/prplmesh/bin/ieee1905_transport /opt/prplmesh/bin/prplmesh_cli 2>/dev/null",
    "gl_mesh_script": "cat /usr/sbin/gl-mesh 2>/dev/null | head -80",
    "prplmesh_db": "ls -la /opt/prplmesh/share/prplmesh_platform_db 2>/dev/null; cat /opt/prplmesh/share/prplmesh_platform_db/* 2>/dev/null | head -40",
    "wpa_config": "grep -Ei 'mesh|1905|onboard|easymesh' /etc/config/wireless 2>/dev/null | head -20",
}
for name, cmd in cmds.items():
    rc, out, err = b.run(cmd, timeout=30)
    print("==== %s ====" % name)
    print(out[:4000] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:300])
    print()

b.close()
