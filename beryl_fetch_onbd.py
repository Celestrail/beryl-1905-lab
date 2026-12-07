"""Read-only: dump Beryl's mesh Lua tree + onboarding-code surfaces to workspace."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "beryl_onbd")
os.makedirs(DEST, exist_ok=True)

b = BerylSSH()

FILES = [
    "/rom/usr/local/lib/lua/5.4/gl/mesh_preconfig.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/onbd.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/onbd_agent.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/controller.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/state_machine.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/features.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/core.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/utils.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/tlv.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/topology.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/multiap.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/node_mngt.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/vendor.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/vendor_controller.lua",
    "/rom/usr/local/lib/lua/5.4/gl/mesh/wld-vendor.lua",
    "/rom/usr/local/lib/lua/5.4/cloud/mesh.lua",
]
print("===== fetch files =====")
for f in FILES:
    rc, out, err = b.run("cat '%s' 2>/dev/null" % f, timeout=30)
    name = os.path.basename(f)
    p = os.path.join(DEST, name)
    with open(p, "w", encoding="utf-8", errors="replace") as fh:
        fh.write(out)
    print("%-28s rc=%d %6d bytes -> %s" % (name, rc, len(out), p))

print()
print("===== preconfig full text (plain source) =====")
rc, out, err = b.run("cat /rom/usr/local/lib/lua/5.4/gl/mesh_preconfig.lua", timeout=30)
print(out)

print("===== who requires gl.mesh.preconfig =====")
rc, out, err = b.run(
    "for f in $(ls /rom/usr/local/lib/lua/5.4/gl/mesh/*.lua /rom/usr/local/lib/lua/5.4/gl/*.lua 2>/dev/null); do "
    "grep -l 'gl.mesh.preconfig' \"$f\" 2>/dev/null; done", timeout=40)
print(out or "(none in plain files - check bytecode strings)")

print("===== prplmesh_cli -c help =====")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c help 2>&1 | sed -n '1,60p'", timeout=30)
print(out or "(empty)")

print("===== i1905d: onboarding-code surface =====")
rc, out, err = b.run(
    "strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'onboarding_code|onboard_code|4.?digit|code' | sort -u",
    timeout=30)
print(out or "(empty)")

b.close()
