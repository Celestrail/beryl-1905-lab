"""Small pass: full i1905d log (post-rotation, should be short) + uds event channel."""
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

print("== [1] i1905d.log: size + lines 1-30 (the RX window) ==")
print(bsh("wc -l /var/log/i1905d.log; sed -n '1,30p' /var/log/i1905d.log | grep -avE 'TX src' | head -30"))

print("\n== [2] any non-TX lines in whole log ==")
print(bsh("grep -avE '^.*TX src' /var/log/i1905d.log 2>/dev/null | tail -25"))

print("\n== [3] uds.lua: socket path + event strings ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/uds.lua 2>/dev/null | grep -aiE '/var/|/tmp/|sock|event|agent|search|path' | sort -u | head -25"))

print("\n== [4] live sockets of i1905d (pid 9453) ==")
print(bsh("ls -la /proc/9453/fd 2>/dev/null | grep -aiE 'sock' | head -8; ls /var/run/gl* /var/run/*.sock /dev/gl* 2>/dev/null | head -15"))

print("\n== [5] i1905d script: how it forwards SEARCH (strings) ==")
print(bsh("strings /usr/sbin/i1905d 2>/dev/null | grep -aiE 'search|forward|notify|event|uds|sock|gl-mesh' | sort -u | head -25"))

b.close()
print("\nDONE")
