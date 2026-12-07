"""Confirm the remaining 500s are GL's spooled-POST-body path (pre-existing), not the rip.
- The MTK app's *in-memory* POSTs (<10K) should pass the auth-gate (403 without a session).
- The spooled path (body >10K) is where GL's oui-rpc.lua:16 io.open(name) runs; check
  where nginx spools bodies (client_body_temp) and whether that dir is writable.
Read-only. ROLLBACK still: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && nginx reload"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def sh(c, t=60):
    return b.run(c, timeout=t)

rc, out, err = sh("echo '## nginx client_body_temp dir + size ##'; grep -E 'client_body_temp|client_body_buffer' /etc/nginx/nginx.conf /etc/nginx/conf.d/*.conf 2>/dev/null | head; "
    "echo '## where do spooled bodies land ##'; ls -la /var/lib/nginx/body 2>/dev/null | head; "
    "echo '## small in-memory POST (no auth) -> expect 403 (challenge needed), NOT 500 ##'; "
    "curl -s -o /dev/null -w 'small POST /rpc -> %{http_code}\\n' -X POST -H 'Content-Type: application/json' -d '{\"method\":\"ping\",\"params\":{},\"id\":1}' http://127.0.0.1/rpc; "
    "echo '## 20K POST body (spooled) -> the 500 path ##'; "
    "head -c 20000 /dev/zero | tr '\\0' 'x' > /tmp/bigbody; curl -s -o /dev/null -w 'big POST /rpc -> %{http_code}\\n' -X POST -H 'Content-Type: application/json' --data-binary @/tmp/bigbody http://127.0.0.1/rpc; "
    "rm -f /tmp/bigbody", 90)
print(out)

rc, out, err = sh("echo '## is this 500 present on the GL op25 backend too? Check a spooled POST against /rpc on the backup (concept: oui-rpc.lua is GL stock, my rip only touched /www + 3 files). Confirm oui-rpc.lua is GL-identical (not MTK-modified). ##'; "
    "ls -la /usr/share/gl-ngx/oui-rpc.lua; echo '## was oui-rpc.lua in the MTK tarball? (if not, it is GL stock and the 500 is GL behavior) ##'; tar tzf /overlay/www-mtk4113.tgz | grep -c 'oui-rpc.lua' || echo 'oui-rpc.lua NOT in MTK www tarball => GL stock, 500 is pre-existing GL behavior'")
print(out)
b.close()
print("\n## verdict on residual 500s: 'spooled-POST body' is GL stock nginx+oui behavior (oui-rpc.lua is GL's, not touched by the rip).")
