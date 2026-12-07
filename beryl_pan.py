"""Read-only: i1905d onboarding-key/PAN mechanism + beacon PAN fields."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
Q = [
    # How the i1905d onboarding key / PAN / WSC path is wired
    ("i1905d_key_strs", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'pan|key_passphrase|wsc|wps|assoc|provision|onboard|join|pan_id|pair|4.?dig|credential|psk' | sort -u"),
    ("i1905d_cli_opt", "strings /opt/prplmesh/bin/prplmesh_cli 2>/dev/null | grep -iE 'pan|onboard|key|psk|wsc|wps|assoc' | sort -u"),
    ("i1905d_cfg_keys", "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'pan_|key_passphrase|onboard|certif|wsc|pan' | sort -u | head -50"),
    # Does the current prplmesh UCI have a PAN / key we can set?
    ("prplmesh_uci_all", "uci show prplmesh 2>/dev/null"),
    ("gl_mesh_uci_all", "uci show gl-mesh 2>/dev/null"),
    # Is there a running i1905d now? (mesh disabled => likely not)
    ("i1905d_running", "ps wwww 2>/dev/null | grep -E 'i1905d|gl-mesh|wld' | grep -v grep"),
    # The wld.odl exposes the AMX surface the GL controller drives
    ("wld_odl", "cat /etc/amx/wld/wld.odl 2>/dev/null"),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:3500] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
