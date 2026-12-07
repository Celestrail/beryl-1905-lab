"""Ground the next step: list prplmesh_cli commands + real GL mesh RPC method names."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
# prplmesh_cli command list
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli 2>&1 | head -50", timeout=20)
print("=== prplmesh_cli usage ===")
print(out.strip() or "(no output)")

# Real GL mesh method names: the ODL/ubus object lists methods in its 'usage'
rc, out, err = b.run("ubus -m i1905d call i1905d 2>&1 | head -60", timeout=20)
print("\n=== i1905d methods (ubus -m) ===")
print(out.strip() or "(none)")
b.close()

# GL mesh RPC method names: grep the gl-router ODL / luajit scripts locally via ssh
rc, out, err = b.run(
    "grep -rhoE '\"[a-z_]+\"' /usr/lib/lua/gl/ /usr/lib/uci2ubus/ 2>/dev/null "
    "| sort -u | grep -iE 'mesh|onboard|wps|adopt|node|enroll|scan|agent' | head -40",
    timeout=40)
print("\n=== GL-side mesh/onboard method-ish names ===")
print(out.strip() or "(none)")
rc, out, err = b.run("ubus list gl-mesh 2>&1 | head; echo ---; ubus list i1905d 2>&1 | head", timeout=20)
print("\n=== ubus objects ===")
print(out.strip() or "(none)")
print("DONE")
