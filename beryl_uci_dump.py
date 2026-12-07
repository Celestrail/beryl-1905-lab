import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== full gl-black_white_list UCI ==")
print(bsh("uci show gl-black_white_list 2>&1"))

print("== how /proc mesh_node is fed (init/script refs, bounded) ==")
print(bsh("grep -rl 'gl-black_white_list' /etc/init.d 2>/dev/null; ls /etc/init.d/ | grep -i 'black\\|white\\|acl\\|netify' 2>/dev/null; "
          "echo '--- /etc/netifyd exists? ---'; ls /etc/netifyd/ 2>/dev/null | head -5; "
          "echo '--- nfa-block conf ---'; cat /etc/netifyd/nfa-block.d/10-app-allow.conf 2>/dev/null | head -20"))

print("== control verb dump ==")
print(bsh("cat /proc/gl-black_white_list/control 2>/dev/null"))

b.close()
print("DONE")
