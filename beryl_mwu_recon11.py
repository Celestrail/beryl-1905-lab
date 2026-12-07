"""READ-ONLY recon 11: the backend seam. Find how the Beryl Control SPA (MTK SDK4 app)
gets its installed-views/menu list (finalMenus/allowRoutes/modules) and where 'easymesh'
would have to be registered. Targets: app.js endpoint strings, nginx API proxy, gl-cloud
ubus surface, any UCI/manifest listing installed views. No writes."""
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

q("echo '## SPA API endpoints (all quoted url-ish strings, dedup) ##'; zcat %s 2>/dev/null | grep -oaE '\"/[a-z0-9_/.-]{3,60}\"' | sort | uniq -c | sort -rn | head -40" % APP, "SPA endpoints")
q("echo '## how finalMenus / allowRoutes / modules get populated (broader context) ##'; zcat %s 2>/dev/null | grep -oaE '.{100}(finalMenus|allowRoutes|modulesNamespaceMap).{150}' | head -12" % APP, "menu population context")
q("echo '## SPA api base (baseURL / axios config) ##'; zcat %s 2>/dev/null | grep -oaE '.{60}baseURL.{120}' | head -4; echo '## any ubus-style path the SPA fetches (cgi-bin/ubus) ##'; zcat %s 2>/dev/null | grep -oaE '(cgi-bin|/ubus)[^\"\\']{0,60}' | sort -u | head -10" % (APP, APP), "api base + ubus fetch")
q("echo '## nginx.conf FULL (API proxy layout) ##'; cat /etc/nginx/nginx.conf 2>/dev/null; echo '## any included conf.d ##'; ls /etc/nginx/conf.d 2>/dev/null; cat /etc/nginx/conf.d/*.conf 2>/dev/null | head -60", "nginx api proxy")
q("echo '## gl-cloud ubus surface (the SPA backend) ##'; ubus list 2>/dev/null | grep -iE '^gl-|cloud'; echo '## system object methods ##'; ubus call system list 2>&1 | head -5; echo '--- try common method names on system ---'; for m in board features modules views installed_views get_features software_feature; do echo \"system.$m: $(ubus call system $m 2>&1 | head -c 120)\"; done; echo '## service object: getSingleServiceStatus style ##'; for m in status service_status get_service module_status; do echo \"service.$m: $(ubus call service $m 2>&1 | head -c 120)\"; done", "backend ubus methods")
q("echo '## any on-box file listing installed UI views/modules (manifest) outside /www/js ##'; grep -rlsiE 'easymesh|installed.?view|available.?view' /etc /usr/lib/lua /usr/share /opt/mtkmesh/island/etc /opt/mtkmesh/island/usr 2>/dev/null | head -15; echo '## island menu.d dir (all menu defs shipped) ##'; ls -la /opt/mtkmesh/island/usr/share/oui/menu.d/ 2>/dev/null", "view manifest + island menu.d")
b.close()
print("\nDONE (read-only: backend seam for installed views)")
