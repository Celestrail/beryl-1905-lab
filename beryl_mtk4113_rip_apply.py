"""APPLY: rip MTK 4.11.3 Beryl Control onto Beryl (presentation layer only).
 1) box: back up GL /www -> /overlay/www-op25-backup.tar.gz (persistent)
 2) PC->box: pipe mtk4113 www tar.gz via exec-stdin (SFTP dead on box)
 3) swap /www; install MTK menu.d/mesh.json + gl-ngx/websocket/mesh.lua + gl-validator.d/mesh.lua
 4) nginx reload + serving checks
ROLLBACK: rm -rf /www; tar xzf /overlay/www-op25-backup.tar.gz; rm the 3 support files; nginx reload.
No engine/UCI/daemon writes."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
b = BerylSSH()
def sh(c, t=300):
    rc, out, err = b.run(c, timeout=t)
    return rc, out, err

print("### 0) box recon: support dirs present?")
rc, out, _ = sh("ls /usr/share/oui 2>/dev/null; echo '--- menu.d ---'; ls /usr/share/oui/menu.d 2>/dev/null | head -5; echo '--- gl-ngx/websocket ---'; ls /usr/share/gl-ngx/websocket 2>/dev/null; echo '--- gl-validator.d ---'; ls /usr/share/gl-validator.d 2>/dev/null | head -5; echo '## free space ##'; df -h / | tail -1")
print(out)

print("\n### 1) back up current GL /www (persistent /overlay)")
rc, out, _ = sh("cd / && tar czf /overlay/www-op25-backup.tar.gz www && ls -la /overlay/www-op25-backup.tar.gz && tar tzf /overlay/www-op25-backup.tar.gz | wc -l", 300)
print(out)

print("\n### 2) pipe MTK 4.11.3 www tarball to box")
local_tgz = os.path.join(ROOT, "www-mtk4113.tgz")
ch = b.client.get_transport().open_session()
ch.exec_command("cat > /tmp/www-mtk4113.tgz")
data = open(local_tgz, "rb").read()
print("sending %d bytes" % len(data))
off = 0
CH = 256*1024
while off < len(data):
    ch.send(data[off:off+CH]); off += CH
    time.sleep(0.03)
time.sleep(1.0)
ch.shutdown_write()
time.sleep(1.0)
while not ch.exit_status_ready():
    if ch.recv_ready(): ch.recv(4096)
    time.sleep(0.2)
print("pipe exit:", ch.recv_exit_status())
rc, out, _ = sh("ls -la /tmp/www-mtk4113.tgz; echo -n '## tarball entries: '; tar tzf /tmp/www-mtk4113.tgz | wc -l; echo -n '## mesh view in tar: '; tar tzf /tmp/www-mtk4113.tgz | grep -c 'views/gl-sdk4-ui-mesh'")
print(out)

print("\n### 3) swap /www -> MTK 4.11.3")
rc, out, _ = sh("rm -rf /www && tar xzf /tmp/www-mtk4113.tgz -C / && echo '## /www now: '; ls /www | head; echo -n '## views: '; ls /www/views | wc -l; echo -n '## app chunk: '; ls /www/js/app.*.js.gz 2>/dev/null; echo -n '## mesh chunk: '; ls /www/views/gl-sdk4-ui-mesh.common.js.gz 2>/dev/null || echo MISSING", 300)
print(out)

def pipetext(text, remote):
    ch2 = b.client.get_transport().open_session()
    ch2.exec_command("cat > %s" % remote)
    ch2.send(text.encode()); time.sleep(0.3); ch2.shutdown_write(); time.sleep(0.5)
    while not ch2.exit_status_ready():
        if ch2.recv_ready(): ch2.recv(4096)
        time.sleep(0.1)
    return ch2.recv_exit_status()

print("\n### 4) MTK support files (rip the MTK menu + live mesh socket + validator)")
files = [
    ("mtk4113_fs/usr/share/oui/menu.d/mesh.json", "/usr/share/oui/menu.d/mesh.json"),
    ("mtk4113_fs/usr/share/gl-ngx/websocket/mesh.lua", "/usr/share/gl-ngx/websocket/mesh.lua"),
    ("mtk4113_fs/usr/share/gl-validator.d/mesh.lua", "/usr/share/gl-validator.d/mesh.lua"),
]
sh("mkdir -p /usr/share/oui/menu.d /usr/share/gl-ngx/websocket /usr/share/gl-validator.d")
for pc_rel, remote in files:
    txt = open(os.path.join(ROOT, pc_rel), "r", encoding="utf-8", errors="replace").read()
    st = pipetext(txt, remote)
    print("  wrote %s (exit %s)" % (remote, st))
rc, out, _ = sh("echo '## menu.d mesh.json on box: ##'; cat /usr/share/oui/menu.d/mesh.json; echo; echo '## websocket/mesh.lua size: ##'; wc -c /usr/share/gl-ngx/websocket/mesh.lua /usr/share/gl-validator.d/mesh.lua")
print(out)

print("\n### 5) nginx reload + serving checks")
rc, out, _ = sh("/etc/init.d/nginx reload >/dev/null 2>&1; sleep 4; echo '## :80 up: '; (netstat -tln 2>/dev/null | grep -q ':80 ' && echo YES || echo NO); "
    "echo '## SPA root (auth redirect 302 ok): ##'; curl -s -o /dev/null -w 'index -> %{http_code}\\n' http://127.0.0.1/; "
    "echo '## MTK app chunk: ##'; curl -s -o /dev/null -w 'app.c7cdd322 -> %{http_code} size=%{size_download}\\n' http://127.0.0.1/js/app.c7cdd322.js; "
    "echo '## mesh view chunk: ##'; curl -s -o /dev/null -w 'mesh chunk -> %{http_code} size=%{size_download}\\n' http://127.0.0.1/views/gl-sdk4-ui-mesh.common.js; "
    "echo '## mesh i18n en: ##'; curl -s -o /dev/null -w 'i18n -> %{http_code}\\n' http://127.0.0.1/i18n/gl-sdk4-ui-mesh.en.json", 120)
print(out)

b.close()
print("\nDONE MTK 4.11.3 rip. ROLLBACK: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && rm -f /usr/share/oui/menu.d/mesh.json /usr/share/gl-ngx/websocket/mesh.lua /usr/share/gl-validator.d/mesh.lua && /etc/init.d/nginx reload")
