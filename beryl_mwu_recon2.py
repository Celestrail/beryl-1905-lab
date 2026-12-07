"""READ-ONLY: locate MTK/prplMesh WEB UI assets on-box + the controller web-API, and
the uhttpd stanza that serves Beryl Control on :80. Decides 'rip MTK UI' = enable-on-box
vs fetch-port. No writes; no touching mesh daemons/config."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:250])

q("echo '## /opt/prplmesh tree (look for web/ui/www/js/html) ##'; find /opt/prplmesh -maxdepth 4 -type d 2>/dev/null | head -40; echo '--- web-ish files under /opt/prplmesh ---'; find /opt/prplmesh -maxdepth 6 \\( -iname '*.html' -o -iname '*.js' -o -iname '*.json' -o -type d -iname 'web' -o -type d -iname 'www' -o -iname '*ui*' \\) 2>/dev/null | head -40", "prplmesh web assets")
q("echo '## /opt/mtkmesh tree ##'; ls -la /opt/mtkmesh 2>/dev/null | head -40; echo '--- web-ish under /opt/mtkmesh ---'; find /opt/mtkmesh -maxdepth 5 \\( -iname '*.html' -o -iname '*.js' -o -type d -iname 'web' -o -type d -iname 'www' -o -iname '*ui*' \\) 2>/dev/null | head -40", "mtkmesh web assets")
q("echo '## any prplmesh web-server / UI binary ##'; find /opt -maxdepth 4 -type f 2>/dev/null | grep -iE 'web|ui|http|server' | head; echo '## beerocks config (web port?); ##'; find /opt/prplmesh -maxdepth 4 -iname '*.json' 2>/dev/null | head -20; for f in $(find /opt/prplmesh -maxdepth 4 -iname '*config*.json' 2>/dev/null | head -5); do echo \"-- $f --\"; grep -iE '\"port\"|web|http|8443|2003|api' \"$f\" 2>/dev/null | head; done", "web server/cfg")
q("echo '## i1905d + gl-mesh ubus methods (what a UI page can call) ##'; ubus -j call i1905d 'status' 2>/dev/null | head -c 400; echo; echo '--- gl-mesh methods ---'; ubus -j call gl-mesh 'status' 2>/dev/null | head -c 400; echo; echo '--- X_PRPLWARE-COM_Controller Configuration ---'; ubus -j call X_PRPLWARE-COM_Controller 'Configuration' 2>/dev/null | head -c 500", "ubus methods")
q("echo '## ALL uhttpd stanzas (find the :80 one that serves Beryl Control) ##'; uci show uhttpd 2>/dev/null; echo '--- does /www/www exist or is /www itself the SPA? ---'; ls -la /www/www 2>/dev/null | head; echo '--- uhttpd process + its actual listen ports ---'; ps w | grep -F uhttpd | grep -v grep; netstat -tlnp 2>/dev/null | grep uhttpd", "uhttpd :80 stanza")
q("echo '## is openprplmesh web shipped anywhere (search filesystem for prplmesh web markers) ##'; grep -rlsiE 'prplmesh|beerocks|cnl' /www 2>/dev/null | head; echo '--- /opt/prplmesh top level ---'; ls -la /opt/prplmesh 2>/dev/null | head -30", "prplmesh web presence")
b.close()
print("\nDONE (read-only mesh UI surface, part 2)")
