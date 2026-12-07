"""READ-ONLY recon 10: (a) does the Beryl Control SPA actually define a mesh ROUTE
(i.e. can it show a mesh page without patching the minified bundle)?  (b) what backend
assembles the SPA menu / 'installed views' (finalMenus / allowRoutes) - the clean seam
to enable mesh inside Beryl Control.  No writes, no engine/UCI touch."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
APP = "/www/js/app.49f8bf32.js.gz"
def q(c, l, t=120):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

q("echo '## (a) does the SPA router register a mesh path? (all router path strings) ##'; zcat %s 2>/dev/null | grep -oaE 'path:\"[^\"]{1,40}\"' | sort | uniq -c | sort -rn | head -40; echo '--- specifically any mesh/easymesh route path ---'; zcat %s 2>/dev/null | grep -oiE 'path:\"[^\"]*mesh[^\"]*\"' | sort -u" % (APP, APP), "SPA router paths")
q("echo '## (b) where finalMenus/allowRoutes come from: the SPA API base + the backend endpoint ##'; zcat %s 2>/dev/null | grep -oaE '(baseURL|base_url|/api/[a-z/_-]+|finalMenus|installedViews|availableViews|modules)[a-zA-Z/_-]{0,30}' | sort | uniq -c | sort -rn | head -25" % APP, "SPA api base")
q("echo '## GL.iNet backend that builds menus/installed-views (lua/ucode) ##'; ls /usr/lib/lua/luci/model 2>/dev/null | head; grep -rlsiE 'finalMenus|installedView|menuList|easymesh|available_view' /usr/lib/lua /usr/share/ucode /www/cgi-bin 2>/dev/null | head; echo '## is the SPA served+API via nginx? (its proxy config) ##'; grep -iE 'proxy_pass|location|root|/www|8080|gl-cloud' /etc/nginx/nginx.conf 2>/dev/null | head -25", "backend menu source + nginx")
q("echo '## empirically: does #/mesh or #/easymesh render (curl the SPA won\\'t tell; but check the SPA for a fallback route) ##'; zcat %s 2>/dev/null | grep -oaE 'path:\"\\*\"|path:\"/[a-z]*\"|redirect|NotFound|fallback' | sort | uniq -c | head" % APP, "fallback route")
b.close()
print("\nDONE (read-only: SPA mesh route presence + backend menu seam)")
