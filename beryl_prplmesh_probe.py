"""Read-only: does stock prplMesh/i1905d expose a standards EasyMesh onboarding knob?"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
Q = [
    ("prplmesh_cli_full", "/opt/prplmesh/bin/prplmesh_cli help 2>&1 | sed -n '1,80p'"),
    ("prplmesh_cli_ver", "/opt/prplmesh/bin/prplmesh_cli version 2>&1"),
    ("i1905d_onboard_strs", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'onboard|pan|wps|wsc|assoc|pair|certif|key|psk|provision|enroll|regis' | sort -u"),
    ("i1905d_cli_strs", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'prplmesh_cli|set_onboard|onboard|add_ap|delete_ap|join' | sort -u | head -40"),
    ("i1905d_env_cfg", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'getenv|GL_MESH|ONBD|/etc/config|prplmesh|\.json|uci' | sort -u | head -40"),
    ("prplmesh_utils_onb", "grep -niE 'onboard|pan|wps|wsc|assoc|psk|key_passphrase' /opt/prplmesh/scripts/prplmesh_utils.sh 2>/dev/null"),
    # Is i1905d even capable of standards onboarding? look for the onboarding state machine strings
    ("i1905d_states", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'idle|discovering|associat|pair|join|controller|agent|gateway' | sort -u | head -40"),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:3500] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
