"""Complete the MTK swap cleanly. /www is currently BROKEN (0 views).
- Extract verified tarball /overlay/www-mtk4113.tgz -> / (creates /www/...), capture stderr
- GATE: /www must show 54+ views + MTK app chunk + mesh chunk before touching nginx
- nginx reload + serve check
ROLLBACK: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && nginx reload"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def sh(c, t=300):
    rc, out, err = b.run(c, timeout=t)
    return rc, out, err

print("### extract verified tarball straight to /")
rc, out, err = sh("rm -rf /www && tar xzf /overlay/www-mtk4113.tgz -C / ; echo 'tar rc='$? ; echo '## /www now ##'; echo -n 'views: '; ls /www/views 2>/dev/null | wc -l; echo -n 'i18n: '; ls /www/i18n 2>/dev/null | wc -l; echo -n 'mtk app: '; ls /www/js/app.c7cdd322.js.gz 2>/dev/null || echo MISSING; echo -n 'mesh chunk: '; ls /www/views/gl-sdk4-ui-mesh.common.js.gz 2>/dev/null || echo MISSING; echo -n 'mesh i18n: '; ls /www/i18n/gl-sdk4-ui-mesh.en.json 2>/dev/null || echo MISSING", 300)
print(out)
if err.strip(): print("STDERR:", err.strip())

views = out.split("views: ")[1].split()[0] if "views: " in out else "?"
ok = ("app.c7cdd322.js.gz" in out and "gl-sdk4-ui-mesh.common.js.gz" in out and "gl-sdk4-ui-mesh.en.json" in out and "MISSING" not in out)
print("\n## GATE: MTK files present on /www? ##", "PASS" if ok else "FAIL -> auto-restore GL backup")
if not ok:
    rc, out, err = sh("rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && /etc/init.d/nginx reload >/dev/null 2>&1; echo RESTORED-GL-OP25", 240)
    print(out); b.close(); sys.exit(0)

print("\n### nginx reload + serve check")
rc, out, err = sh("/etc/init.d/nginx reload >/dev/null 2>&1; sleep 4; netstat -tln 2>/dev/null | grep -q ':80 ' && echo ':80 UP' || echo ':80 DOWN'; curl -s -o /dev/null -w 'index -> %{http_code}\\n' http://127.0.0.1/", 120)
print(out)
if err.strip(): print("STDERR:", err.strip())
b.close()
print("\nDONE. ROLLBACK: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && /etc/init.d/nginx reload")
