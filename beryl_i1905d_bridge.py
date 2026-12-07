"""How does i1905d forward agent-scan events to gl-mesh's onbd layer?
[1] what i1905d binary actually loads (strings for .lua paths)
[2] onbd_relay.lua — the suspected i1905d->gl-mesh event bridge
[3] current i1905d process cmdline + open fds
"""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] i1905d binary: which lua files does it load? ==")
print(bsh("strings /usr/sbin/i1905d 2>/dev/null | grep -aiE '\\.lua|/usr/(local/)?lib/lua|gl/mesh' | sort -u | head -20"))
print("-- i1905d start script --")
print(bsh("cat /etc/init.d/i1905d 2>/dev/null | head -40"))

print("\n== [2] gl/mesh/onbd_relay.lua (the event bridge) ==")
print(bsh("ls -la /usr/local/lib/lua/5.4/gl/mesh/onbd_relay.lua 2>/dev/null; echo --; strings /usr/local/lib/lua/5.4/gl/mesh/onbd_relay.lua 2>/dev/null | grep -aiE 'agent|scan|candidate|probe|gl_ie|OUI|event|subscrib|ubus|amx|X_' | sort -u | head -40"))

print("\n== [3] i1905d process ==")
print(bsh("P=$(pidof i1905d | awk '{print $1}'); echo pid=$P; cat /proc/$P/cmdline 2>/dev/null | tr '\\0' ' '; echo; ls -la /proc/$P/cwd /proc/$P/exe 2>/dev/null | head -4"))

b.close()
print("\nDONE")
