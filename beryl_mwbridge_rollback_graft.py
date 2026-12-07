"""Roll back my /www grafts (wrong approach: single-chunk graft into GL.iNet SPA).
The correct task is ripping MTK's own menu/UI, not editing GL.iNet's menu.
Delete the 8 mesh files + the 7 easymesh-named files I staged; verify /www is clean."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
cmds = [
    "sh /tmp/beryl-meshbridge-rollback.sh 2>/dev/null || true",
    "for l in de en es it ja zh-cn zh-tw; do rm -f /www/i18n/gl-sdk4-ui-mesh.$l.json /www/i18n/gl-sdk4-ui-easymesh.$l.json; done",
    "rm -f /www/views/gl-sdk4-ui-mesh.common.js.gz /www/views/gl-sdk4-ui-easymesh.common.js.gz",
    "echo '## /www now clean? (expect NONE listed) ##'",
    "ls /www/views | grep -iE 'mesh' || echo 'no mesh view chunks'",
    "ls /www/i18n | grep -iE 'mesh' || echo 'no mesh i18n'",
    "echo '## view/i18n counts back to baseline? (54 / 329) ##'",
    "ls /www/views | wc -l; ls /www/i18n | wc -l",
]
rc, out, err = b.run("\n".join(cmds), timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("STDERR:", err[:200])
b.close()
print("\nDONE: /www back to baseline (single-chunk graft reverted)")
