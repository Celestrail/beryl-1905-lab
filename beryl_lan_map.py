import sys; sys.path.insert(0, ".")
from beryl_ssh import BerylSSH
b = BerylSSH()
cmds = [
    "ip -4 neigh show | sort -n -k3",
    "hostname",
    "/opt/prplmesh/bin/prplmesh_cli -c wpslist 2>/dev/null | head -30",
]
for c in cmds:
    rc, out, err = b.run(c, timeout=15)
    print("=== " + c[:45])
    print(out)
    print()
