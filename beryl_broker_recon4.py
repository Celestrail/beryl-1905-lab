"""Read-only: design the ffi.copy nil-guard patch.
[1] /usr/sbin/gl-mesh - text or binary? top 30 lines? what does it require/dofile?
[2] is mesh_core.lua bytecode too? confirm the crash module is only broker (common/ is in package)
[3] broker.lua strings: ffi / copy / Agent.Info / require shape (confirm ffi.copy call form)
[4] how the AMX entry loads modules: package.path / cpath env, any preload hook (etc/amx, UCI)
[5] does eco (the AMX runtime) honor any env var for a Lua preload/auto-exec?
[6] confirm current state: gl-mesh up, crash count frozen, 195 blocked live
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22
SCRIPT = r'''
echo "=== [1] /usr/sbin/gl-mesh entry (text or binary?) ==="
xxd -l 16 /usr/sbin/gl-mesh 2>/dev/null
echo "--- is it a shebang lua? ---"
head -1 /usr/sbin/gl-mesh 2>/dev/null
echo "--- first 30 lines (if text) ---"
head -30 /usr/sbin/gl-mesh 2>/dev/null
echo "--- grep require/dofile/setup at top ---"
grep -anE "require|dofile|package\.(path|cpath)|ffi|preload|setup_main|main" /usr/sbin/gl-mesh 2>/dev/null | head -30

echo ""
echo "=== [2] mesh_core.lua + the 'common' tree (bytecode or text?) ==="
find / -xdev -path /proc -prune -o -name 'mesh_core.lua' -print 2>/dev/null | while read f; do
  echo "## $f"; xxd -l 8 "$f" 2>/dev/null; done
echo "--- what package ships files/common/mesh_core + files/mesh_shared/broker ---"
for f in $(find / -xdev -path /proc -prune -o -name 'mesh_core.lua' -o -name 'broker.lua' -print 2>/dev/null); do
  echo "$f"; done
# find which opkg owns gl/mesh bytecode
grep -rlsE "gl/mesh/broker.lua|mesh_shared" /usr/lib/opkg/info/*.list 2>/dev/null | head
grep -iE "Package: gl-sdk5-mesh|Package: gl-mesh" /usr/lib/opkg/info/*.control 2>/dev/null | head

echo ""
echo "=== [3] broker.lua ffi/copy/Agent.Info shape (strings) ==="
B=/usr/local/lib/lua/5.4/gl/mesh/broker.lua
strings -n 4 "$B" 2>/dev/null | grep -aiE "ffi|copy|Agent.Info|PRPLWARE|require|nil|cb|on_agent" | head -40

echo ""
echo "=== [4] AMX module path / preload hooks ==="
echo "--- /etc/amx tree ---"; ls -R /etc/amx 2>/dev/null | head -40
echo "--- UCI for amx/eco preload ---"; uci show 2>/dev/null | grep -iE "amx|eco|preload|lua" | head
echo "--- env of running eco gl-mesh (LUA_PATH/CPATH/preload) ---"
for p in /proc/[0-9]*; do c=$(tr -d '\0' < "$p/cmdline" 2>/dev/null); case "$c" in *gl-mesh*) echo "PID ${p#/proc/} env:"; tr '\0' '\n' < "$p/environ" 2>/dev/null | grep -iE "LUA|AMX|ECO|PRELOAD|GL_" | head; break;; esac; done

echo ""
echo "=== [5] does eco read a preload file? ==="
strings /usr/bin/eco 2>/dev/null | grep -iE "preload|LUA_INIT|auto_exec|startup.*lua|require.*guard|LUA_PATH" | head
echo "eco version: $(/usr/bin/eco --version 2>&1 | head -2)"

echo ""
echo "=== [6] current state ==="
echo "gl-mesh ubus up: $(ubus list 2>/dev/null | grep -c gl-mesh)"
echo "crash count: $(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"
echo "195 blocked live: $(nft list ruleset 2>/dev/null | grep -ac 'MAC_24')"
echo DONE-RECON4
'''

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25, allow_agent=False, look_for_keys=False)
    return c
c = connect()
ch = c.get_transport().open_session(); ch.settimeout(60)
ch.exec_command("cat > /tmp/recon4.sh"); ch.sendall(SCRIPT.encode()); ch.close(); c.close()
c = connect()
ch = c.get_transport().open_session(); ch.settimeout(180)
ch.exec_command("sh /tmp/recon4.sh")
out=b""
while True:
    d=ch.recv(1<<20)
    if d: out+=d
    elif ch.exit_status_ready(): break
print("rc=%d\n%s" % (ch.recv_exit_status(), out.decode(errors="replace")))
c.close()


