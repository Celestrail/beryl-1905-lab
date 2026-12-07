"""Read-only: dump the GL.iNet mesh ODL definition files (plain text) to find any
tunable onboarding-code / PAN / allow-list variable surface."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
files = [
    "wld_definitions.odl", "wld_accesspoint.odl", "wld_endpoint.odl",
    "wld_radio.odl", "wld_ssid.odl", "wld_mld.odl",
]
for f in files:
    rc, out, err = b.run("cat /etc/amx/wld/%s 2>/dev/null" % f, timeout=30)
    print("==== %s ====" % f)
    print(out if out.strip() else "(empty)")
    print()

# Also: does i1905d / prplmesh expose an UCI/CLI knob for onboarding key / PAN / allow list?
Q2 = [
    ("prplmesh_cli_help", "/opt/prplmesh/bin/prplmesh_cli --help 2>&1 | head -60 || /opt/prplmesh/bin/prplmesh_cli -h 2>&1 | head -60"),
    ("i1905d_help", "/usr/sbin/i1905d --help 2>&1 | head -40"),
    ("mesh_utils", "cat /opt/prplmesh/scripts/prplmesh_utils.sh 2>/dev/null | grep -niE 'onboard|pan|key|code|assoc|wsc' | head -40"),
    # is wld.lua decompilable? check lua version + look for a .lua source anywhere
    ("lua_src", "find / -name 'wld*.lua*' 2>/dev/null; find / -name '*.lua' -path '*mesh*' 2>/dev/null | head"),
    ("lua_version", "head -c 4 /etc/amx/wld/wld.lua | xxd 2>/dev/null || head -c 4 /etc/amx/wld/wld.lua | od -An -tx1"),
]
for name, cmd in Q2:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:3000] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
