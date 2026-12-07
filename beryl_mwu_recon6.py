"""READ-ONLY recon 6: (a) how the SPA builds installedViewMaps + what mesh chunk/i18n
filenames it requests; (b) whether /www is writable + persistent (reboot-safe); so the
web-view merge can be done exactly + made to survive reboot without touching the engine."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

q("echo '## how installedViewMaps / installedViews is built (bounded context) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '.{80}installedViewMaps.{200}' | head -6; echo '## how a view chunk is requested (dynamic import pattern) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '.{60}(views/|common\\.js|import\\().{80}' | grep -iE 'view|chunk|import|\\.common' | head -12", "installedViewMaps build + chunk request")
q("echo '## is there a manifest the SPA fetches listing available views? (bounded) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE 'installedViews[^,]{0,120}' | head -6; echo '## any .json/.js manifest under /www root ##'; ls /www/*.json 2>/dev/null; ls /www/views/*.json 2>/dev/null | head; echo '## does /www/i18n already hold other gl-sdk4-ui-* .json (pattern the SPA loads)? ##'; ls /www/i18n | head -20", "views manifest + i18n pattern")
q("echo '## exact island files to copy (source of truth) ##'; ls -la /opt/mtkmesh/island/www/views/ 2>/dev/null; echo '--- i18n ---'; ls /opt/mtkmesh/island/www/i18n/ 2>/dev/null; echo '## do the SPA-served i18n files live at /www/i18n as .json (uncompressed) or .gz? ##'; ls -la /www/i18n | head -12", "island copy set + /www i18n form")
q("echo '## /www filesystem: writable? persistent (not a tmpfs/overlay that resets)? ##'; mount | grep -E '/www|/opt ' ; echo '--- df ---'; df -h 2>/dev/null | grep -E 'Filesystem|/www|/opt|overlay|squash' ; echo '--- test write to /www (then remove) ---'; touch /www/_meshbridge_test 2>&1 && echo 'WRITE OK' || echo 'WRITE DENIED'; ls -la /www/_meshbridge_test 2>/dev/null; rm -f /www/_meshbridge_test 2>/dev/null; echo '--- is /www part of a writable ext4/ubifs or squashfs? ---'; ls -ld /www; cat /proc/mounts 2>/dev/null | grep -E '/www|/opt|/overlay|rootfs' | head", "/www writable + persistent")
q("echo '## does the SPA actually lazy-load a per-view chunk by name? (find the import map / chunk registry) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE 'gl-sdk4-ui-[a-z-]+' | sort -u | head; echo '--- specifically the mesh one expected by app? ---'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE 'gl-sdk4-ui-mesh[a-z0-9.-]*' | sort -u; echo '## how many /www/views/*.common.js.gz (baseline) ##'; ls /www/views/*.common.js.gz 2>/dev/null | wc -l", "chunk registry + baseline")
b.close()
print("\nDONE (read-only: view-map build + /www persistence)")
