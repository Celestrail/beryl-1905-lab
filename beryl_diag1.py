"""Diagnose current /www + staging state, then complete the swap cleanly.
- Is /www currently GL-op25 (54 views, app.49f8bf32), MTK (app.c7cdd322), or BROKEN (0 views)?
- Did /overlay/www-mtk-staged extract? (tar internal layout is 'www/...')
- Complete: extract staging properly, verify MTK files on disk, swap, reload nginx.
ROLLBACK armed throughout."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def sh(c, t=300):
    rc, out, err = b.run(c, timeout=t)
    return rc, out, err

rc, out, _ = sh("echo '## /www state ##'; echo -n 'views: '; ls /www/views 2>/dev/null | wc -l; echo -n 'app: '; ls /www/js/app.*.js.gz 2>/dev/null; "
    "echo '## /overlay/www-mtk-staged ##'; ls -la /overlay/www-mtk-staged 2>/dev/null; echo -n 'staged files: '; find /overlay/www-mtk-staged -type f 2>/dev/null | wc -l; "
    "echo '## /overlay/www-mtk4113.tgz tar internal top-level: ##'; tar tzf /overlay/www-mtk4113.tgz 2>/dev/null | head -5", 120)
print(out)
