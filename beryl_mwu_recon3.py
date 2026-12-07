"""READ-ONLY recon 3: how is the mesh UI *served* (oui-httpd / island / port) and what
are the REAL ubus methods for the mesh control objects. No writes, no mesh-engine touch."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:250])

q("echo '## is the island/oui web server running? (ps) ##'; ps w | grep -iE 'oui|island|httpd|nginx|gl-gw' | grep -v grep; echo '## all LISTEN ports now ##'; netstat -tlnp 2>/dev/null | grep LISTEN", "web servers + listen ports")
q("echo '## island tree (full, shallow) ##'; find /opt/mtkmesh/island -maxdepth 3 2>/dev/null | head -60", "island tree")
q("echo '## island http config (port/docroot/api) ##'; for f in $(find /opt/mtkmesh/island -maxdepth 5 -iname '*.json' -o -iname '*.conf' -o -iname '*.yaml' 2>/dev/null | head -20); do echo \"-- $f --\"; grep -iE 'port|docroot|root|listen|api|808|844|2003|/www|oui' \"$f\" 2>/dev/null | head -6; done", "island http cfg")
q("echo '## real ubus methods: i1905d ##'; ubus -j call i1905d 2>&1 | head -c 300; echo; echo '## gl-mesh methods ##'; ubus -j call gl-mesh 2>&1 | head -c 300; echo; echo '## X_PRPLWARE-COM_Controller methods ##'; ubus -j call X_PRPLWARE-COM_Controller 2>&1 | head -c 400", "ubus real methods")
q("echo '## how does :80 relate to :8080? (proxy?) ##'; ps w | grep -iE 'nginx|gl-cloud|gl-gateway|stubby' | grep -v grep | head; echo '## /www is the SPA; is gl-sdk4-ui-mesh referenced anywhere in /www? ##'; grep -rls 'sdk4-ui-mesh\\|sdk4-ui-mesh' /www 2>/dev/null | head; echo '## app.js route for mesh? (bounded) ##'; grep -oaE 'mesh[a-zA-Z-]*' /www/js/app.*.js.gz 2>/dev/null | sort -u | head -20", "port 80 vs 8080 + mesh route")
q("echo '## is there a GL.iNet 'island' init service that starts the mesh UI server? ##'; ls /etc/init.d | grep -iE 'oui|island|mesh|mtk'; echo '## gl-mesh init (READ ONLY) ##'; sed -n '1,40p' /etc/init.d/gl-mesh 2>/dev/null", "island init")
b.close()
print("\nDONE (read-only mesh UI serving + control-method recon)")
