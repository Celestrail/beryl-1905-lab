"""Decisive recon v3 - deploy a clean shell script to Beryl via raw exec stdin, run it.
Answers: runtime broker.lua text-vs-bytecode, gl-mesh cwd + files/ tree, crash lines, stability."""
import os, sys, time, base64
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22

SCRIPT = r'''
echo "=== [0] full init.d/gl-mesh ==="
cat /etc/init.d/gl-mesh 2>/dev/null

echo ""
echo "=== [1] all broker.lua / mesh_core.lua + files/ trees ==="
find /usr /etc /root /tmp /var -xdev \( -name broker.lua -o -name mesh_core.lua \) 2>/dev/null
echo "--- mesh_shared dirs ---"
find /usr /etc /root /tmp /var -xdev -type d -name mesh_shared 2>/dev/null
echo "--- files/common dirs ---"
find /usr /etc /root /tmp /var -xdev -type d -path '*files/common' 2>/dev/null

echo ""
echo "=== [2] classify on-disk candidates (head hex + strings) ==="
for f in $(find /usr /etc /root /tmp /var -xdev -name broker.lua 2>/dev/null); do
  echo "## $f"
  xxd "$f" 2>/dev/null | head -1
  strings "$f" 2>/dev/null | head -3
done

echo ""
echo "=== [3] start gl-mesh, find PID + cwd via /proc ==="
/etc/init.d/gl-mesh start 2>&1 | head -3
sleep 6
echo "--- procs matching gl-mesh / eco ---"
for p in /proc/[0-9]*; do
  c=$(tr -d '\0' < "$p/cmdline" 2>/dev/null)
  case "$c" in
    *gl-mesh*|*eco*) echo "$p :: $c" ;;
  esac
done | head -8
echo "--- cwd of gl-mesh procs ---"
for p in /proc/[0-9]*; do
  c=$(tr -d '\0' < "$p/cmdline" 2>/dev/null)
  case "$c" in
    *gl-mesh*) readlink "$p/cwd" 2>/dev/null ;;
  esac
done | sort -u | head -4

echo ""
echo "=== [4] runtime cwd files/ tree + crash lines ==="
CWD=$(for p in /proc/[0-9]*; do c=$(tr -d '\0' < "$p/cmdline" 2>/dev/null); case "$c" in *gl-mesh*) readlink "$p/cwd" 2>/dev/null ;; esac; done | sort -u | head -1)
echo "CWD=$CWD"
echo "--- mesh_shared listing ---"; ls -la "$CWD/files/mesh_shared/" 2>/dev/null | head
echo "--- common listing ---";     ls -la "$CWD/files/common/" 2>/dev/null | head
echo "### broker.lua head hex";   xxd "$CWD/files/mesh_shared/broker.lua" 2>/dev/null | head -1
echo "### broker.lua 128-152";    sed -n '128,152p' "$CWD/files/mesh_shared/broker.lua" 2>/dev/null
echo "### mesh_core.lua head hex"; xxd "$CWD/files/common/mesh_core.lua" 2>/dev/null | head -1
echo "### mesh_core.lua 485-495";  sed -n '485,495p' "$CWD/files/common/mesh_core.lua" 2>/dev/null

echo ""
echo "=== [5] stability guard ==="
echo "crash count now: $(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"
echo "gl-mesh ubus up: $(ubus list 2>/dev/null | grep -c gl-mesh)"
sleep 20
echo "crash count +20s: $(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"
echo "DONE"
'''

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
              allow_agent=False, look_for_keys=False)
    return c

# push script via raw stdin
c = connect()
ch = c.get_transport().open_session()
ch.exec_command("cat > /tmp/recon3.sh")
ch.sendall(SCRIPT.encode())
ch.close()   # closes stdin, flushes
print("script bytes pushed: %d" % len(SCRIPT))
c.close()

# run it
c = connect()
ch = c.get_transport().open_session()
ch.settimeout(120)
ch.exec_command("sh /tmp/recon3.sh")
out = b""
while True:
    d = ch.recv(1 << 20)
    if d:
        out += d
    else:
        if ch.exit_status_ready():
            break
rc = ch.recv_exit_status()
print("run rc=%d\n" % rc)
print(out.decode(errors="replace"))
c.close()
print("PULL-DONE")

