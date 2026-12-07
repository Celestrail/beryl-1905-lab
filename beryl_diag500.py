"""Diagnose the 500s on the MTK app: which request fails + nginx error log + opkg module state.
Read-only."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def sh(c, t=60):
    return b.run(c, timeout=t)

rc, out, err = sh("echo '## nginx error log tail ##'; tail -25 /var/log/nginx/error.log 2>/dev/null; echo; echo '## opkg db: mesh UI packages? ##'; opkg status 2>/dev/null | grep -i 'gl-sdk4-ui-mesh\\|gl-sdk5-mesh\\|gl-wld\\|mesh' | head; echo '## is gl-sdk4-ui-mesh in /lib/opkg? ##'; ls /lib/opkg/info 2>/dev/null | grep -i mesh; echo '## menu.d now (box) ##'; ls /usr/share/oui/menu.d/ | head -60; echo '## does oui menu builder error on unknown module? check oui-rpc.lua menu code (bounded) ##'; grep -n 'menu.d' /usr/share/gl-ngx/oui-rpc.lua 2>/dev/null | head; grep -n 'installed' /usr/share/gl-ngx/oui-rpc.lua 2>/dev/null | head -10")
print(out)
if err.strip(): print("STDERR:", err.strip()[:500])

rc, out, err = sh("echo '## curl root with browser-ish headers ##'; curl -s -o /dev/null -w 'GET / -> %{http_code}\\n' -H 'User-Agent: Mozilla/5.0' http://127.0.0.1/; echo '## curl /rpc (needs nonce; expect 401/500 not 500-crash) ##'; curl -s -o /dev/null -w 'GET /rpc -> %{http_code}\\n' http://127.0.0.1/rpc; echo '## /index.html direct ##'; curl -s -o /dev/null -w 'GET /index.html -> %{http_code}\\n' http://127.0.0.1/index.html")
print(out)

rc, out, err = sh("echo '## logread recent nginx/ngx errors ##'; logread -e 300 2>/dev/null | grep -iE 'ngx|lua|nginx' | tail -12")
print(out)
b.close()
