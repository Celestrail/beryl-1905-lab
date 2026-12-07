"""READ-ONLY recon 8: find how the Beryl Control SPA builds its view registry
(allowRoutes / installedViewMaps / menuList) and whether 'mesh'/'easymesh' is in it, and
what data source (backend API / ubus / a JSON) populates it. This is the last gate to
make the mesh page show up. No writes."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

# the main app chunk; also any other /www/js/*.js.gz that could hold the router
q("echo '## all /www/js chunks ##'; ls /www/js/*.js.gz 2>/dev/null; echo '## which chunk holds installedViewMaps/allowRoutes/menuList? ##'; for f in /www/js/*.js.gz; do n=$(zcat \"$f\" 2>/dev/null | grep -oaE 'installedViewMaps|allowRoutes|menuList' | sort -u | tr '\\n' ','); [ -n \"$n\" ] && echo \"  $f : $n\"; done", "which chunk holds the registry")
q("echo '## does the SPA registry actually list mesh/easymesh as an installed view? ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '\"(mesh|easymesh|easy-mesh)\"' | sort | uniq -c; echo '## allowRoutes array literal (bounded) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE 'allowRoutes[^\\)]{0,60}\\)[^\\]]{0,200}\\]' | head -3; echo '## is there a JSON manifest under /www the SPA fetches (views/modules)? ##'; ls /www/*.json /www/manifest* /www/config* 2>/dev/null; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE 'get\\([^)]{0,30}(manifest|views|modules|features|installedViews)[^)]{0,40}\\)' | head", "registry contents + manifest source")
q("echo '## what backend call populates installedViewMaps? (search for the assignment to v / the Map build) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '.{0,80}new Map\\(.{0,140}' | grep -iE 'view|feature|module|install' | head -6; echo '## the moduleStatus/feature detection the SPA does (softwareFeature/hardwareFeature source) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '(softwareFeature|hardwareFeature|moduleStatus|getInstalledViews|viewList)[^{]{0,10}' | sort | uniq -c | head", "registry population")
q("echo '## ubus: is there an object that reports installed UI views/modules to the SPA? ##'; ubus list 2>/dev/null | grep -iE 'system|service|module|feature|view|gl-' | head; echo '## system ubus methods (the SPA backend) ##'; ubus call system 2>&1 | head -20; echo '## service ubus (getSingleServiceStatus was referenced) ##'; ubus call service 2>&1 | head -20", "backend ubus for views")
b.close()
print("\nDONE (read-only: SPA view-registry source)")
