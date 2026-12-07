import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=50):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] where is direct_candidate_allowed set? (what makes it true) ==")
print(bsh("grep -an 'direct_candidate_allowed' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null"))

print("== [2] add_node_white_list_runtime_mac - signature + callers ==")
print(bsh("grep -an 'add_node_white_list_runtime' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null"))

print("== [3] is it a gl-mesh ubus method? (node_mngt_frontend / add_nodes) ==")
print(bsh("grep -an 'add_node_white_list\\|white_list\\|whitelist\\|node_white' /usr/local/lib/lua/5.4/gl/mesh/controller.lua /usr/local/lib/lua/5.4/gl/mesh/node_mngt*.lua 2>/dev/null | head -20"))

print("== [4] onbd_controller.lua:500-540 - the actual decision block (readable) ==")
print(bsh("sed -n '500,545p' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null"))

print("== [5] any uci/features flag gating direct candidates ==")
print(bsh("uci show gl-mesh 2>/dev/null | grep -iE 'direct|candidat|white|allow'; echo '---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/features.lua 2>/dev/null | grep -iE 'direct|candidat|whitel|allow_join|preconfig' | head"))

print("== [6] where 'blocked' list + preconfig come from (is 193/195 factory_mac preconfig'd?) ==")
print(bsh("grep -an 'blocked\\|preconfig\\|precfg\\|PRECONFIG' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | head -20; "
          "echo '--- factory/preconfig store on disk ---'; "
          "ls -la /etc/gl-mesh* /var/lib/gl-mesh* /etc/glinet/mesh* 2>/dev/null | head; "
          "grep -rliE 'ALCLB2A55934|ALCLB2B28282|ac:8f:a9:fa:82|e0:1f:2b:d1' /etc /var/lib /tmp 2>/dev/null | head"))
b.close()
print("DONE")
