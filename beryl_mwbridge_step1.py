"""Mesh-UI bridge step 1: re-key the island's mesh assets to the SPA's view key.
The SPA (gl-sdk4-ui app) gate is installedViewMaps.has("easymesh") and it fetches
  /views/gl-sdk4-ui-${view}.common.js  and  /i18n/gl-sdk4-ui-${view}.<lang>.json
so the island's 'mesh'-named assets must ALSO be present under 'easymesh' names.
This step: copy the 8 mesh files to their easymesh names in /www (idempotent),
then READ-ONLY locate the backend producer of finalMenus/allowRoutes (menu builder)
so step 2 can register the menu entry. No engine/UCI/damon touches."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
LANGS = ["de","en","es","it","ja","zh-cn","zh-tw"]
def q(c, l, t=120):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

# --- step 1: easymesh-named copies (idempotent) ---
cmds = ["cp -a /opt/mtkmesh/island/www/views/gl-sdk4-ui-mesh.common.js.gz /www/views/gl-sdk4-ui-easymesh.common.js.gz && echo 'easymesh view chunk ok'"]
cmds += ["cp -a /opt/mtkmesh/island/www/i18n/gl-sdk4-ui-mesh.%s.json /www/i18n/gl-sdk4-ui-easymesh.%s.json && echo '  i18n easymesh %s ok'" % (L, L, L) for L in LANGS]
cmds.append("echo '## on-disk now: mesh + easymesh sets ##'; ls /www/views | grep -E 'mesh'; echo '--- i18n ---'; ls /www/i18n | grep -E 'mesh'")
rc, out, err = b.run("\n".join(cmds), timeout=60)
print("### 1) easymesh-named asset set:\n" + (out if out.strip() else "(empty)"))
if err.strip(): print("STDERR:", err[:200])

# --- step 2 (read-only): find the backend menu builder for finalMenus/allowRoutes ---
q("echo '## who on the box (outside /www/js) references finalMenus / allowRoutes / easymesh ##'; grep -rls 'finalMenus\\|allowRoutes\\|easymesh' /usr/lib/lua /usr/share/ucode /etc /www/cgi-bin /www/js 2>/dev/null | grep -v 'www/js/app' | head -20", "menu builder refs")
q("echo '## the gl-cloud / ucode CGI menu endpoint: search ubus luci object methods ##'; ubus call luci 2>&1 | head -25; echo '## luci-rpc methods ##'; ubus call luci-rpc 2>&1 | head -25", "luci ubus methods")
q("echo '## is there a UCI that lists installed UI views/modules the backend reads? ##'; uci show glconfig 2>/dev/null | grep -iE 'view|menu|module|feature|sdk' | head -15; echo '## gl-sdk4 config files ##'; ls /etc/config | grep -iE 'sdk|ui|gl_' | head -20", "uci view registry")
q("echo '## bounded: find the SPA request that carries finalMenus (nginx access logs?) ##'; ls /var/log/nginx 2>/dev/null | head; tail -5 /var/log/nginx/access.log 2>/dev/null | cut -c1-160", "nginx log")
b.close()
print("\nDONE: easymesh assets staged; menu-builder source identified (or not) -> step 2 diff next.")
