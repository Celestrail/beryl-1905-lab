"""Pin down the GL.iNet onboarding-code gate: config knobs + i1905d/gl-mesh strings."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
Q = [
    ("i1905d_onboard_strs", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'onboard|enroll|certif|pin|4.?digit|code|psk|key_id|pan_.*key|WSC|vendor_specific|WPS' | sort -u | head -80"),
    ("i1905d_config_env", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'getenv|CONFIG|/etc/|uci|json|\.cfg' | sort -u | head -40"),
    ("gl-mesh_onboard_strs", "strings /usr/sbin/gl-mesh 2>/dev/null | grep -iE 'onboard|enroll|code|serial|accept|reject|ALCL|4.*digit|pan|wsc|wps' | sort -u | head -60"),
    ("stored_gl_code", "grep -rniE 'onboard.*code|join_code|4.*digit|alcl' /etc /overlay /files 2>/dev/null | grep -v Binary | head -30"),
    ("prplmesh_opt_list", "strings /opt/prplmesh/bin/prplmesh_cli 2>/dev/null | grep -iE 'onboard|certif|pin|key|pan' | sort -u | head -40"),
    ("i1905d_ver", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'i1905d|prplmesh|version|prpl_|build' | head -20"),
    ("proc_gl_hwinfo", "cat /proc/gl-hw-info/device_mac 2>/dev/null; echo; ls /proc/gl-hw-info 2>/dev/null"),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:4000] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
