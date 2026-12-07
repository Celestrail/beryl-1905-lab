"""Find the i1905d runtime tree: files/mesh_shared/i1905d.lua + onbd_relay.lua + who starts i1905d."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] find i1905d.lua everywhere ==")
print(bsh("find / -xdev -name 'i1905d.lua' 2>/dev/null | head; echo --; find / -xdev -name 'onbd_relay.lua' 2>/dev/null | head"))

print("\n== [2] what dir does the running i1905d use as cwd? ==")
print(bsh("for p in $(ls /proc | grep -E '^[0-9]+$'); do c=$(cat /proc/$p/cmdline 2>/dev/null | tr '\\0' ' '); case \"$c\" in *i1905d*) echo \"pid=$p cmd=$c cwd=$(readlink /proc/$p/cwd 2>/dev/null)\";; esac; done"))

print("\n== [3] who starts i1905d? (init/procd) ==")
print(bsh("grep -rl 'i1905d' /etc/init.d/ /etc/rc*.d/ 2>/dev/null | head -5"))
print(bsh("procd show 2>/dev/null | grep -aiE 'i1905d|gl-mesh' | head -6"))

b.close()
print("\nDONE")
