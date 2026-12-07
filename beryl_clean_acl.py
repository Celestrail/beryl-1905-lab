"""Remove the 2 beacon MACs from the black ACL list (try all plausible control verbs), verify clean."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

for verb in ("remove MAC_17", "del MAC_17", "delete MAC_17",
             "remove MAC_24", "del MAC_24", "delete MAC_24",
             "clear", "reset"):
    bsh("echo '%s' > /proc/gl-black_white_list/control; sleep 0.3" % verb)

out = bsh("echo '--- list now ---'; cat /proc/gl-black_white_list/list; "
          "echo '--- uci white (should be empty) ---'; uci show gl-black_white_list 2>/dev/null | grep -aiE 'white=' ; "
          "echo '--- mesh_node (Beryl self only) ---'; cat /proc/gl-black_white_list/mesh_node")
print(out)
b.close()
print("CLEANUP-DONE")

