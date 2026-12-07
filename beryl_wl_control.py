import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=50):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] control file protocol: how add_node_white_list_runtime_mac writes ==")
print(bsh("cat /proc/gl-black_white_list/control 2>/dev/null; echo '--- help-ish ---'; "
          "echo 'help' > /proc/gl-black_white_list/control 2>&1 | head; "
          "grep -an -B2 -A8 'add_node_white_list_runtime_mac' /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua 2>/dev/null | grep -aE 'control|write|add|del|mesh_node' | head -15"))

print("== [2] try the control protocol variants ==")
out = bsh("echo '--- current ---'; cat /proc/gl-black_white_list/mesh_node; "
          "echo '--- try add via control: \"add MAC_17\" ---'; "
          "echo 'add MAC_17' > /proc/gl-black_white_list/control 2>&1; echo rc=$?; "
          "echo 'add MAC_24' > /proc/gl-black_white_list/control 2>&1; echo rc=$?; "
          "sleep 1; echo '--- after ---'; cat /proc/gl-black_white_list/mesh_node")
print(out)

print("== [3] if still missing, try the 'list' file + debug ==")
out = bsh("cat /proc/gl-black_white_list/list 2>/dev/null; echo '---debug---'; cat /proc/gl-black_white_list/debug 2>/dev/null | head -10")
print(out if out.strip() else "(empty)")
b.close()
print("DONE")

