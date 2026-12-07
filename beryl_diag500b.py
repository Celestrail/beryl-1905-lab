"""Find the CURRENT /rpc 500 cause (post-validator-fix). Read-only."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def sh(c, t=60):
    return b.run(c, timeout=t)

rc, out, err = sh("echo '## nginx error log - latest 20 lines ##'; tail -20 /var/log/nginx/error.log 2>/dev/null")
print(out)

rc, out, err = sh("echo '## distinct lua error lines (dedup) ##'; grep -oE 'runtime error: [^,]+' /var/log/nginx/error.log 2>/dev/null | sort | uniq -c | sort -rn | head")
print(out)
b.close()
