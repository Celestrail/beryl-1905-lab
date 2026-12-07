"""Verify + force-clean the MTK app 500s.
1) md5 of /usr/share/gl-validator.d/mesh.lua on box vs local (the fix target)
2) grep the validator's md5 line properly
3) nginx FULL restart (drop any cached precompiled chunk), not just reload
4) /rpc should be 403 (auth) not 500; and 'bad constant' should be absent from the newest log
5) confirm no NEW 'bad constant' within the last 300s window
ROLLBACK: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && /etc/init.d/nginx reload
"""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
b = BerylSSH()
def sh(c, t=90):
    return b.run(c, timeout=t)

local = os.path.join(ROOT, "mtk4113_fs", "usr", "share", "gl-validator.d", "mesh.lua")
lmd5 = hashlib.md5(open(local, "rb").read()).hexdigest()
print("local validator md5:", lmd5)

rc, out, err = sh("echo '## box validator md5 + bytes + magic ##'; md5sum /usr/share/gl-validator.d/mesh.lua; wc -c /usr/share/gl-validator.d/mesh.lua; head -c4 /usr/share/gl-validator.d/mesh.lua | od -An -tx1")
print(out)
lines = [l for l in out.splitlines() if l.startswith(lmd5)]
print("## box md5 matches local?", bool(lines))

print("\n### nginx FULL restart (drop cached chunk)")
rc, out, err = sh("/etc/init.d/nginx stop >/dev/null 2>&1; sleep 2; /etc/init.d/nginx start >/dev/null 2>&1; sleep 4; netstat -tln 2>/dev/null | grep -q ':80 ' && echo ':80 UP' || echo ':80 DOWN'; curl -s -o /dev/null -w 'GET / -> %{http_code}\\n' http://127.0.0.1/; curl -s -o /dev/null -w 'POST /rpc (no auth) -> %{http_code} (expect 403, NOT 500)\\n' -X POST -H 'Content-Type: application/json' http://127.0.0.1/rpc", 120)
print(out)
if err.strip(): print("STDERR:", err.strip()[:300])

print("\n### newest nginx errors: any 'bad constant' in the last 20 lines?")
rc, out, err = sh("tail -20 /var/log/nginx/error.log 2>/dev/null | grep -c 'bad constant in precompiled chunk' | tr -d ' ' | sed 's/^/bad-constant-count-last-20=/'; echo '## last 4 non-timeout error lines: ##'; grep 'error' /var/log/nginx/error.log | grep -v 'tcp socket connect timed out' | tail -4")
print(out)
b.close()
print("\nDONE. ROLLBACK: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && /etc/init.d/nginx reload")
