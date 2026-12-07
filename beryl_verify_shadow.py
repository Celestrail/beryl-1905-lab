"""Verify the overlay shadow is in effect on core.lua (text guard, not lower bytecode).
Also confirm the guard will load: simulate gl-mesh's require order in isolation."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22
CORE = "/usr/local/lib/lua/5.4/gl/mesh/core.lua"
OCORE = "/overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua"

SCRIPT = r'''
echo "=== which core.lua does the merged filesystem resolve? ==="
echo "real path: $(realpath /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null)"
echo "size: $(stat -c '%s' /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null)"
echo "head bytes: $(xxd -l 8 /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null | head -1)"
echo "first line: $(head -1 /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null | cut -c1-50)"
echo "overlay text file: $(ls -la /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null)"
echo "overlay file head: $(head -2 /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null | tr '\n' ' ')"

echo ""
echo "=== simulate require order in isolation (safe, no gl-mesh) ==="
SECHO "ffi resolved: $(lua5.4 -e 'local f,e=pcall(require,"ffi"); print(f and type(package.loaded.ffi) or e)' 2>&1)"

echo ""
echo "=== is the SHADOW what gl-mesh actually loads? ==="
# gl-mesh loads core.lua through its package.path. Check what path pattern resolves it, and whether
# that path hits /usr/local/lib/lua/5.4 (overlay-shadowed) vs another dir.
echo "package.path as gl-mesh sees it (from /usr/sbin/gl-mesh strings + runtime):"
for p in /proc/[0-9]*; do c=$(tr -d '\0' < "$p/cmdline" 2>/dev/null); case "$c" in *gl-mesh*) echo "pid ${p#/proc/}"; tr '\0' '\n' < "$p/environ" 2>/dev/null | grep -iE 'LUA_PATH|LUA_CPATH' || echo "(no LUA_PATH env)"; break;; esac; done
echo ""
echo "DONE-VERIFY"
'''

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25, allow_agent=False, look_for_keys=False)
    return c
c = connect()
SCRIPT2 = SCRIPT
ch = c.get_transport().open_session(); ch.settimeout(60)
ch.exec_command("cat > /tmp/verify.sh"); ch.sendall(SCRIPT2.encode()); ch.shutdown_write(); ch.close()
ch = c.get_transport().open_session(); ch.settimeout(90)
ch.exec_command("sh /tmp/verify.sh")
out=b""
while True:
    d=ch.recv(1<<20)
    if d: out+=d
    elif ch.exit_status_ready(): break
print(out.decode(errors="replace"))
c.close()

