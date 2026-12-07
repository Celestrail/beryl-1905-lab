"""Step 1: understand the runtime whitelist writer (add_node_white_list_runtime_mac) + /proc/gl-black_white_list,
add both beacons' factory MACs, then re-fire SEARCH + re-trigger scan + capture verdict."""
import os, sys, json, hashlib, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A] /proc/gl-black_white_list interface ==")
print(bsh("ls -la /proc/gl-black_white_list/ 2>/dev/null; "
          "echo '--- mesh_node current ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; "
          "echo '--- mesh_iface current ---'; cat /proc/gl-black_white_list/mesh_iface 2>/dev/null; "
          "echo '--- uci gl-black_white_list ---'; uci show gl-black_white_list 2>/dev/null | head -20"))

print("== [B] add_node_white_list_runtime_mac impl (mesh-utils.lua, readable region) ==")
print(bsh("grep -an -B3 -A15 'add_node_white_list_runtime_mac' /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua 2>/dev/null | head -40"))

# add both MACs
print("== [C] add beacons to runtime mesh_node whitelist ==")
out = bsh("echo '=== via /proc (add semantics) ==='; "
          "echo 'MAC_17' > /proc/gl-black_white_list/mesh_node 2>&1; "
          "echo 'MAC_24' > /proc/gl-black_white_list/mesh_node 2>&1; "
          "echo '--- current after ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null")
print(out)

# if that syntax was wrong, read the util and use the exact call
print("== [D] current state after add ==")
print(bsh("cat /proc/gl-black_white_list/mesh_node 2>/dev/null; echo '---'; uci show gl-black_white_list 2>/dev/null | grep -iE 'mesh' | head"))

b.close()
print("DONE-A")

