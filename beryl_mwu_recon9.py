"""READ-ONLY recon 9: extract the SPA's mesh route/menu definition (view key, chunk
name, i18n key, route path, menu parent) and how allowRoutes/installedViewMaps get
filtered, to decide: drop the correctly-NAMED chunk (native page appears) vs build a
standalone mesh page. No writes, no engine/UCI touch."""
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

q("echo '## all contexts around the literal easymesh (the gate key) ##'; zcat %s 2>/dev/null | grep -oaE '.{60}easymesh.{160}' | head -12" % APP, "easymesh contexts")
q("echo '## all contexts around a mesh route/view def (path+view+icon together) ##'; zcat %s 2>/dev/null | grep -oaE '.{40}(path:\"[^\"]*mesh[^\"]*\"|view:\"[^\"]*mesh[^\"]*\").{200}' | head -12; echo '## menu def entries mentioning mesh ##'; zcat %s 2>/dev/null | grep -oaE '\\{[^{}]*mesh[^{}]*\\}' | head -12" % (APP, APP), "mesh route/menu defs")
q("echo '## where allowRoutes is SET (assignment to allowRoutes, bounded) ##'; zcat %s 2>/dev/null | grep -oaE '.{0,40}allowRoutes[=:] {0,3}.{0,220}' | head -8; echo '## the allowRoutes filter predicate (installed/enable check) ##'; zcat %s 2>/dev/null | grep -oaE 'allowRoutes[=:] [^;]{0,120}(filter|includes|some|every)[^;]{0,140}' | head -8" % (APP, APP), "allowRoutes population")
q("echo '## does the SPA fetch chunk by a DIFFERENT name than gl-sdk4-ui-mesh? (all gl-sdk4-ui-* names present in bundle) ##'; zcat %s 2>/dev/null | grep -oaE 'gl-sdk4-ui-[a-z0-9-]+' | sort | uniq -c | sort -rn | head -40; echo '## is gl-sdk4-ui-easymesh referenced anywhere? ##'; zcat %s 2>/dev/null | grep -oaE 'gl-sdk4-ui-easymesh[^\"\\']{0,20}' | sort -u" % (APP, APP), "chunk name map")
q("echo '## the SPA chunk fetch function context (how view->filename) ##'; zcat %s 2>/dev/null | grep -oaE '.{80}views/gl-sdk4-ui-.{120}' | head -4" % APP, "chunk fetch pattern")
b.close()
print("\nDONE (read-only: exact mesh view-key + chunk-name + gate)")
