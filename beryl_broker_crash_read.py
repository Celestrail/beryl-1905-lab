"""Read the gl-mesh crash site to confirm the nil + whether a null-guard fixes it.
[1] broker.lua lines ~120-160 (the ffi.copy + the callback)
[2] mesh_core.lua lines ~470-505 (the cb that invokes broker)
[3] git/version: is broker.lua readable plain (patchable on-disk) or in the bundle?
[4] is gl-mesh STILL crash-looping right now? (2 reads 15s apart)
[5] quick: what AMX path/event feeds this cb (the agent-info that has nil)
Read-only."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    last = "(err)"
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t)
            last = (out or "").strip()
            break
        except Exception:
            time.sleep(2)
    return last

print("== [1] broker.lua crash region ==")
print(bsh("sed -n '120,160p' /usr/local/lib/lua/5.4/gl/mesh/broker.lua 2>/dev/null || "
          "find / -name broker.lua 2>/dev/null | head -3"))
print("\n== [2] mesh_core.lua cb region ==")
print(bsh("sed -n '470,505p' /usr/local/lib/lua/5.4/gl/common/mesh_core.lua 2>/dev/null || "
          "sed -n '470,505p' /usr/local/lib/lua/5.4/gl/mesh/mesh_core.lua 2>/dev/null || "
          "find / -name mesh_core.lua 2>/dev/null | head -3"))

print("\n== [3] is broker.lua on-disk plain text? ==")
print("size:", bsh("wc -c /usr/local/lib/lua/5.4/gl/mesh/broker.lua 2>/dev/null"))
print("head:", bsh("head -c 40 /usr/local/lib/lua/5.4/gl/mesh/broker.lua 2>/dev/null | od -c | head -2"))

print("\n== [4] still crash-looping? ==")
p1 = bsh("ps -A 2>/dev/null | grep -a 'eco /usr/sbin/gl-mesh' | grep -av grep | awk '{print $1}'")
print("gl-mesh pid now:", p1 or "(EMPTY)")
time.sleep(15)
p2 = bsh("ps -A 2>/dev/null | grep -a 'eco /usr/sbin/gl-mesh' | grep -av grep | awk '{print $1}'")
print("15s later:", p2 or "(EMPTY)")
print("looping:", bool(p1 and p2 and p1 != p2))

print("\n== [5] the AMX event feeding the cb + last crash in gl-mesh log ==")
print(bsh("grep -a 'broker.lua:147\\|ffi.copy\\|mesh_core.lua:490' /var/log/gl-mesh 2>/dev/null | tail -5"))
print("-- subscription path in the crash (core N path ...) --")
print(bsh("grep -aE 'create subscription|subscription active' /var/log/gl-mesh 2>/dev/null | grep -ai agent | tail -4"))
b.close()
print("\nDONE")
