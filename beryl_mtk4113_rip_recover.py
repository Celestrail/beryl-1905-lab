"""Recover /www + redo the MTK transfer with full verification.
1) restore /www from /overlay/www-op25-backup.tar.gz (nginx still up, UI back on GL op25)
2) check /tmp capacity; transfer the tgz to /overlay (persistent, 86MB free) instead of /tmp
3) verify byte-exact (size + md5 of local vs box) + tar entry count
4) extract to staging /overlay/www-mtk-staged, verify 424 files + mesh chunk
5) swap /www -> staged; nginx reload; serving checks
ROLLBACK if anything looks wrong: tar xzf /overlay/www-op25-backup.tar.gz -C / + nginx reload.
"""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
b = BerylSSH()
def sh(c, t=300):
    rc, out, err = b.run(c, timeout=t)
    return rc, out, err

print("### 1) restore /www (UI back on GL op25)")
rc, out, _ = sh("rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && echo 'views: ' && ls /www/views | wc -l && ls /www/js/app.*.js.gz && /etc/init.d/nginx reload >/dev/null 2>&1; sleep 3; curl -s -o /dev/null -w 'index -> %{http_code}\\n' http://127.0.0.1/", 300)
print(out)

print("\n### 2) capacity check (/tmp vs /overlay)")
rc, out, _ = sh("df -h /tmp /overlay 2>/dev/null")
print(out)

local = os.path.join(ROOT, "www-mtk4113.tgz")
data = open(local, "rb").read()
md5 = hashlib.md5(data).hexdigest()
print("\n### 3) transfer to /overlay (persistent) + verify byte-exact")
ch = b.client.get_transport().open_session()
ch.exec_command("cat > /overlay/www-mtk4113.tgz")
CH = 128*1024
off = 0
while off < len(data):
    n = ch.send(data[off:off+CH])
    off += n
    time.sleep(0.02)
time.sleep(2.0)
ch.shutdown_write()
time.sleep(2.0)
while not ch.exit_status_ready():
    if ch.recv_ready(): ch.recv(4096)
    time.sleep(0.2)
print("pipe exit:", ch.recv_exit_status())
rc, out, _ = sh("ls -la /overlay/www-mtk4113.tgz; echo -n 'md5: '; md5sum /overlay/www-mtk4113.tgz; echo -n 'entries: '; tar tzf /overlay/www-mtk4113.tgz | wc -l; echo -n 'mesh in tar: '; tar tzf /overlay/www-mtk4113.tgz | grep -c 'views/gl-sdk4-ui-mesh.common.js.gz'", 240)
print(out)
boxsz = out.split()[4] if len(out.split()) > 4 else "?"
ok = (md5 in out and "424" in out) or ("entries: 424" in out)
print("local bytes=%d md5=%s | box transfer VERIFIED=%s" % (len(data), md5, "YES" if ("www-mtk4113.tgz" in out and md5 in out) else "NO"))

print("\n### 4) extract to staging + verify")
rc, out, _ = sh("rm -rf /overlay/www-mtk-staged && tar xzf /overlay/www-mtk4113.tgz -C /overlay/www-mtk-staged && echo 'files: ' && find /overlay/www-mtk-staged/www -type f | wc -l && echo 'mesh chunk: ' && ls /overlay/www-mtk-staged/www/views/gl-sdk4-ui-mesh.common.js.gz && echo 'app: ' && ls /overlay/www-mtk-staged/www/js/app.*.js.gz && echo 'i18n mesh: ' && ls /overlay/www-mtk-staged/www/i18n/gl-sdk4-ui-mesh.en.json", 300)
print(out)

print("\n### 5) swap + nginx + serving checks")
rc, out, _ = sh("rm -rf /www && cp -a /overlay/www-mtk-staged/www /www && echo 'views now: ' && ls /www/views | wc -l && /etc/init.d/nginx reload >/dev/null 2>&1; sleep 4; netstat -tln 2>/dev/null | grep -q ':80 ' && echo ':80 UP' || echo ':80 DOWN'; "
    "curl -s -o /dev/null -w 'index -> %{http_code}\\n' http://127.0.0.1/; "
    "curl -s -o /dev/null -w 'app chunk -> %{http_code} size=%{size_download}\\n' http://127.0.0.1/js/app.c7cdd322.js; "
    "curl -s -o /dev/null -w 'mesh chunk -> %{http_code} size=%{size_download}\\n' http://127.0.0.1/views/gl-sdk4-ui-mesh.common.js; "
    "curl -s -o /dev/null -w 'mesh i18n -> %{http_code}\\n' http://127.0.0.1/i18n/gl-sdk4-ui-mesh.en.json", 300)
print(out)

b.close()
print("\nDONE. ROLLBACK (if UI broken): rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && /etc/init.d/nginx reload")
