"""READ-ONLY: find EXACTLY how the AdGuard UI stores a persistent client, by
creating ONE throwaway client via the box's own tooling is risky; instead just
inspect: does the GL.iNet AdGuard config have a documented clients path? What does
AGH 0.107.73 expect in yaml (json tags) for persistent clients? We learned:
  persistent: []   ->  list of client objects with keys:
    name, ip, id (int), filtering_enabled, safesearch_enabled,
    blocked_services_disabled, parental_enabled, disabled
We already confirmed via the binary strings:
    struct fields: id, name, ip, description, disabled,
    filtering_enabled, parental_enabled, safesearch_enabled,
    blocked_services_disabled, upstream_mode, upstream_dns
  and the fatal 'id required' means id must be a NON-EMPTY int.
So the fix is simply: add  id: <int>  to each client object.
This script just RE-CONFIRMS AdGuard is serving now + prints the exact
one-line edit needed (for you / for the UI), WITHOUT changing anything yet."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=60):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

print("## confirm AdGuard is UP + serving right now (should be, on known-good)")
q("echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; echo '## 3053? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; echo '## serving? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; echo '## current persistent (expect []) ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml", "AGH health + current state")

print("## the EXACT one-line change that will work (add id:int to the client object)")
q("echo 'Replace the persistent block with (note the INTEGER id:1 line - that is what was missing):'; echo '  persistent:'; echo '    - id: 1'; echo '      name: \"StarHub-box-mother\"'; echo '      description: \"StarHub STB .221 - no ad-block, fibre egress (C)\"'; echo '      ip: \"192.168.8.221/32\"'; echo '      filtering_enabled: false'; echo '      safesearch_enabled: false'; echo '      blocked_services_disabled: false'; echo '      parental_enabled: false'; echo '  (all other keys unchanged). Backup .bak-mwanc already exists.'", "the exact fix (not applied yet)")

b.close()
print("\nNo changes made. AdGuard should be UP. Next: either (a) drive the UI to add this client, or (b) apply this one YAML block + restart with a 3053-serving gate/auto-revert. I'll ask which you prefer since it touches shared DNS.")
