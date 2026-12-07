"""READ-ONLY recon 5: the authoritative GL.iNet island-merge procedure + the SPA mesh
gate, so the 'bridge' = run GL.iNet's own apply (or mirror it), not a hand-rolled copy.
No writes; no mesh-daemon/UCI touch."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

q("echo '## /opt/mtkmesh/pkg/apply.sh (the island installer = how GL.iNet merges it) ##'; cat /opt/mtkmesh/pkg/apply.sh 2>/dev/null; echo '## rollback.sh ##'; cat /opt/mtkmesh/pkg/rollback.sh 2>/dev/null", "island apply/rollback")
q("echo '## MANIFEST.sha256 (what the island installs where) ##'; head -60 /opt/mtkmesh/pkg/MANIFEST.sha256 2>/dev/null", "island manifest")
q("echo '## island own web framework: is there a standalone oui-httpd to run? ##'; ls /opt/mtkmesh/island/usr/lib/oui-httpd 2>/dev/null | head; ls /opt/mtkmesh/island/usr/share/oui 2>/dev/null | head; echo '## island www docroot root ##'; ls /opt/mtkmesh/island/www 2>/dev/null; echo '## does island ship an index.html / app.js of its own? ##'; find /opt/mtkmesh/island/www -maxdepth 2 -iname 'index.html' -o -iname 'app*.js*' 2>/dev/null", "island web framework")
q("echo '## SPA app.js: the mesh menu/route gate (bounded context) ##'; zcat /www/js/app.49f8bf32.js.gz 2>/dev/null | grep -oaE '.{120}mesh.{160}' | grep -iE 'route|menu|path|view|support|enable|mode|config|gl-mesh|show' | head -25", "SPA mesh gate")
q("echo '## which view chunk does the SPA expect for mesh (exact filename it fetches)? ##'; zcat /www/js/app.49f8bf32.js.gz 2>/dev/null | grep -oaE 'gl-sdk[45]-ui-mesh[a-z0-9.-]*' | sort -u; echo '## i18n filename the SPA expects ##'; zcat /www/js/app.49f8bf32.js.gz 2>/dev/null | grep -oaE 'gl-sdk4-ui-mesh' | sort -u | head", "expected chunk names")
q("echo '## is gl-mesh UCI the SPA gate? (mode/controller vs router/agent) ##'; uci show gl-mesh 2>/dev/null | head; echo '## does the SPA check glconfig for a mesh flag? ##'; uci show glconfig 2>/dev/null | grep -iE 'mesh|inited' | head", "uci gate")
b.close()
print("\nDONE (read-only: island apply path + SPA mesh gate)")
