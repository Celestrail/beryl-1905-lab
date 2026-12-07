import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=50):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] actual gl-mesh rejection reason in the scan window (20:29-20:32) ==")
print(bsh("grep -ah '2026/12/05 20:3' /var/log/gl-mesh /tmp/log/gl-mesh* 2>/dev/null | grep -aiE 'agent scan|candidat|vie|direct|blocked|preconfig|adding|allow' | tail -25; "
          "echo '--- i1905d relay/forward of the SEARCH to gl-mesh? ---'; "
          "grep -ah '2026/12/05 20:3' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -aiE 'relay|forward|AP_AUTOCONFIGURATION_SEARCH' | tail -10"))

print("== [2] mesh_node write protocol - try the control verbs ==")
out = bsh("echo 'BEFORE:'; cat /proc/gl-black_white_list/mesh_node; "
          "for v in 'mesh_node add MAC_17' 'add_mesh_node MAC_17' 'mesh add MAC_17' 'node add MAC_17'; do "
          "  echo \"  [control: $v]\"; echo \"$v\" > /proc/gl-black_white_list/control 2>&1; echo \"    rc=$?\"; done; "
          "sleep 1; echo 'AFTER control-verbs:'; cat /proc/gl-black_white_list/mesh_node; "
          "echo '--- try direct append to mesh_node (in-place) ---'; "
          "cat /proc/gl-black_white_list/mesh_node > /tmp/_mn; echo 'MAC_17' >> /tmp/_mn; echo 'MAC_24' >> /tmp/_mn; "
          "cp /tmp/_mn /proc/gl-black_white_list/mesh_node 2>&1 || echo 'cp-rc='$?; "
          "echo 'FINAL mesh_node:'; cat /proc/gl-black_white_list/mesh_node")
print(out)

print("== [3] how add_node_white_list_runtime_mac writes (readable string context) ==")
print(bsh("grep -aoE 'add_node_white_list_runtime_mac.{0,200}' /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua 2>/dev/null | head -3; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua 2>/dev/null | grep -aiE 'mesh_node|control|append|write' | head -15"))

print("== [4] undo my black-ACL pollution: are the 2 MACs in the ACL 'list' and does mode matter? ==")
print(bsh("echo 'ACL list now:'; cat /proc/gl-black_white_list/list; echo 'uci mode:'; uci get gl-black_white_list.global.mode; "
          "echo '--- try to remove from ACL if they landed there: control remove ---'; "
          "echo 'remove MAC_17' > /proc/gl-black_white_list/control 2>&1; echo 'remove MAC_24' > /proc/gl-black_white_list/control 2>&1; "
          "sleep 1; echo 'ACL after remove:'; cat /proc/gl-black_white_list/list"))
b.close()
print("DONE")

