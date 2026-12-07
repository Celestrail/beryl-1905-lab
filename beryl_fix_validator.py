"""Fix the corrupted gl-validator.d/mesh.lua with a BINARY-exact transfer.
Root cause: previous text-mode pipe mangled luac-5.4 bytecode -> every /rpc aborted (500).
1) compute local md5 of mtk4113_fs/usr/share/gl-validator.d/mesh.lua
2) send RAW bytes via exec-stdin 'cat > file' (channel.send takes bytes, no encode)
3) md5-verify on box, reload nginx, confirm /rpc no longer 500 (expect 403 auth gate)
Other 2 support files (websocket/mesh.lua text + menu.d/mesh.json) are fine - leave them."""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
b = BerylSSH()
def sh(c, t=60):
    return b.run(c, timeout=t)

local = os.path.join(ROOT, "mtk4113_fs", "usr", "share", "gl-validator.d", "mesh.lua")
data = open(local, "rb").read()
md5 = hashlib.md5(data).hexdigest()
print("local validator mesh.lua: %d bytes, md5=%s, magic=%s" % (len(data), md5, data[:4].hex()))

# backup the (corrupt) one first
sh("cp /usr/share/gl-validator.d/mesh.lua /overlay/gl-validator-mesh.lua.corrupt 2>/dev/null; echo 'backup ok'")

# binary transfer via raw exec-stdin
ch = b.client.get_transport().open_session()
ch.exec_command("cat > /usr/share/gl-validator.d/mesh.lua")
CH = 64*1024
off = 0
while off < len(data):
    n = ch.send(data[off:off+CH]); off += n
    time.sleep(0.02)
time.sleep(1.0)
ch.shutdown_write(); time.sleep(1.0)
while not ch.exit_status_ready():
    if ch.recv_ready(): ch.recv(4096)
    time.sleep(0.1)
print("pipe exit:", ch.recv_exit_status())

rc, out, err = sh("echo -n 'box md5: '; md5sum /usr/share/gl-validator.d/mesh.lua; echo -n 'box bytes: '; wc -c /usr/share/gl-validator.d/mesh.lua; echo -n 'box magic: '; head -c4 /usr/share/gl-validator.d/mesh.lua | od -An -tx1")
print(out)
m = [l for l in out.splitlines() if 'gl-validator.d/mesh.lua' in l and 'corrupt' not in l]
boxm = [l.split()[0] for l in m if len(l.split()) >= 2]
print("\nlocal md5:      ", md5)
print("box md5:        ", boxm[0] if boxm else "(not found)")
print("MD5 MATCH:", bool(boxm) and md5 == boxm[0])

print("\n### nginx reload + /rpc should be auth-gated (403), NOT 500")
rc, out, err = sh("/etc/init.d/nginx reload >/dev/null 2>&1; sleep 4; "
    "curl -s -o /dev/null -w 'GET / -> %{http_code}\\n' http://127.0.0.1/; "
    "curl -s -o /dev/null -w 'GET /rpc -> %{http_code} (expect 403 auth, NOT 500)\\n' http://127.0.0.1/rpc; "
    "echo '## error log tail (expect no new precompiled-chunk errors) ##'; tail -4 /var/log/nginx/error.log 2>/dev/null", 120)
print(out)
b.close()
print("\nDONE. If /rpc still 500s, revert validator: cp /overlay/gl-validator-mesh.lua.corrupt /usr/share/gl-validator.d/mesh.lua (but that was corrupt too) - better: rm /usr/share/gl-validator.d/mesh.lua && nginx reload (valid_rpc will skip missing mesh validator).")
