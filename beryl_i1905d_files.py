"""Find i1905d's runtime tree (files/mesh_shared/i1905d.lua) - it must be unpacked somewhere."""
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

print("== i1905d process identity ==")
print(bsh("P=$(pidof i1905d | awk '{print $1}'); echo pid=$P; readlink /proc/$P/cwd; readlink /proc/$P/exe; tr '\\0' ' ' < /proc/$P/cmdline; echo"))

print("\n== search: i1905d.lua / mesh_shared anywhere ==")
print(bsh("find / -name 'i1905d.lua' 2>/dev/null; find / -name 'mesh_shared' -maxdepth 6 2>/dev/null; find /tmp -maxdepth 3 -name '*.lua' 2>/dev/null | head -10"))

print("\n== /usr/sbin/i1905d: lua or native? ==")
print(bsh("head -c 80 /usr/sbin/i1905d | od -A d -c | head -8"))
print("-- embedded lua marker? --")
print(bsh("grep -c 'i1905' /usr/sbin/i1905d 2>/dev/null; file /usr/sbin/i1905d 2>/dev/null"))

print("\n== /tmp top-level (runtime unpack dirs) ==")
print(bsh("ls /tmp/ | head -40"))

b.close()
print("\nDONE")
