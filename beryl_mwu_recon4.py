"""READ-ONLY recon 4: real ubus methods on the mesh control objects (native ubus,
no -j flag) + the island mesh.json menu def + whether /www SPA has a mesh route.
Decides the exact data-call mapping for the mesh UI page. No writes."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

q("echo '## i1905d methods ##'; ubus call i1905d 2>&1 | head -30; echo '## gl-mesh methods ##'; ubus call gl-mesh 2>&1 | head -30; echo '## X_PRPLWARE-COM_Controller methods ##'; ubus call X_PRPLWARE-COM_Controller 2>&1 | head -40", "real ubus methods")
q("echo '## island mesh.json menu def (how MTK registers the mesh page in oui menu) ##'; cat /opt/mtkmesh/island/usr/share/oui/menu.d/mesh.json 2>/dev/null | head -40; echo '## is there a menu.d loader config? ##'; ls /opt/mtkmesh/island/usr/share/oui 2>/dev/null; cat /opt/mtkmesh/island/usr/share/oui/*.json 2>/dev/null | head -20", "island menu def")
q("echo '## island init.d: gl-mesh + prplmesh (what starts what) ##'; cat /opt/mtkmesh/island/etc/init.d/gl-mesh 2>/dev/null | head -60; echo '## prplmesh init ##'; cat /etc/init.d/prplmesh 2>/dev/null | head -40; echo '## uci-defaults for prplmesh ##'; cat /opt/mtkmesh/island/etc/uci-defaults/prplmesh 2>/dev/null | head -40; cat /opt/mtkmesh/island/etc/uci-defaults/99-gl-mesh 2>/dev/null | head -40", "init + uci-defaults")
q("echo '## island_manifest.json (what the island is) ##'; head -40 /opt/mtkmesh/island/island_manifest.json 2>/dev/null; echo '## is the island already unpacked/active? (pkg vs island) ##'; ls /opt/mtkmesh/pkg 2>/dev/null | head; ls /opt/prplmesh/bin 2>/dev/null", "island manifest + pkg state")
q("echo '## does /www SPA reference a mesh view at all? (uncompressed search, bounded) ##'; for f in /www/js/app.*.js.gz; do echo \"-- $f --\"; zcat \"$f\" 2>/dev/null | grep -oaE '\"mesh\"|/mesh|mesh[A-Z][a-zA-Z]*Page|mesh[a-z-]*' 2>/dev/null | sort -u | head -20; done; echo '## /www/views listing ##'; ls /www/views 2>/dev/null; echo '## /www/i18n mesh? ##'; ls /www/i18n 2>/dev/null | grep -iE 'mesh' | head", "SPA mesh route check")
q("echo '## island www full tree (what the served page would be) ##'; find /opt/mtkmesh/island/www -maxdepth 4 2>/dev/null | head -40; echo '## island views js (the actual page) ##'; ls -la /opt/mtkmesh/island/www/views 2>/dev/null", "island www tree")
b.close()
print("\nDONE (read-only: ubus methods + island menu + SPA route + init)")
