"""READ-ONLY recon 7 (final): the installedViewMaps construction + the view-name<->chunk
mapping, so the mesh menu gate ('easymesh') can be satisfied by just adding the chunk.
Then I'll merge. Also snapshot /www baseline for rollback. No writes, no engine touch."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

q("echo '## how installedViewMaps (v) is built: search for where the Map is populated ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '.{0,40}installedViewMaps.{0,30}' | head; echo '## search for a view-name list / array the SPA treats as installed ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '\\[\\s*\"(acl-view|adguardhome|mesh|easymesh|wireless|internet)[^\\]]{0,200}' | head -8", "installedViewMaps population")
q("echo '## find the static list of view keys the SPA knows (the one .some(has(t)) uses) ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '\\[(\x27|\\\")?(acl-view|adguardhome|adblock|dns|internet|wireless|mesh|vpndashboard|ovpnserver|wgserver|qos)[^\\]]{0,240}' | head -12; echo '## the easymesh<->mesh mapping / icon registry ##'; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '.{0,60}(easymesh|mesh)[^.]{0,80}(icon|view|chunk|common|import|\\\")' | head -15", "view key list + easymesh mapping")
q("echo '## confirm the fetch returns .gz for .js request (uhttpd gzip mapping): does /views/...js resolve? ##'; echo 'existing view served as .js:'; curl -s -o /dev/null -w '  /views/gl-sdk4-ui-home.common.js -> %{http_code} type=%{content_type} size=%{size_download}\\n' http://192.168.8.1:8080/views/gl-sdk4-ui-home.common.js; echo 'mesh chunk NOT yet (expect 404):'; curl -s -o /dev/null -w '  /views/gl-sdk4-ui-mesh.common.js -> %{http_code}\\n' http://192.168.8.1:8080/views/gl-sdk4-ui-mesh.common.js; echo 'i18n form:'; curl -s -o /dev/null -w '  /i18n/gl-sdk4-ui-home.en.json -> %{http_code} type=%{content_type}\\n' http://192.168.8.1:8080/i18n/gl-sdk4-ui-home.en.json", "how .js/.js.gz + i18n are served")
q("echo '## /www baseline (rollback list) ##'; ls /www/views | wc -l; echo '## i18n baseline count ##'; ls /www/i18n | wc -l; echo '## is there a view-install manifest the SPA reads to know what to show? (search www root) ##'; ls -la /www/*.json /www/manifest* 2>/dev/null; zcat /www/js/app.*.js.gz 2>/dev/null | grep -oaE '(manifest|installedViews|viewList|availableViews)[^a-z]{0,4}' | sort -u | head", "rollback baseline + manifest")
b.close()
print("\nDONE (read-only final: menu gate + serving + baseline)")
