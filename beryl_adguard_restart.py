"""ACTIVATE the AdGuard persistent-client exemption by RESTARTING the adguardhome
service (AGH re-reads config.yaml on start). Confirm the box clients load.
Reversible: config.yaml.bak-mwanc holds the pre-change state."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])
    return out

print("## 1) restart adguardhome (re-reads config.yaml with the 2 StarHub persistent clients)")
q("/etc/init.d/adguardhome restart; sleep 6; echo '## new AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1, $2, $3}'", "restart adguardhome", 120)

print("\n## 2) confirm AGH is back up + DNS answering on 3053 (egress sanity via its own resolver not required; just process + port)")
q("sleep 2; echo '## AGH alive? ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | head -1; echo '## AGH listening on 3053? ##'; netstat -lunp 2>/dev/null | grep ':3053' || (command -v ss >/dev/null && ss -lunp 2>/dev/null | grep ':3053') || echo 'port check unavailable'; echo '## AGH start log (should show loading N persistent clients) ##'; logread -e 300 2>/dev/null | grep -iE 'AdGuardHome' | tail -12", "AGH post-restart health")

print("\n## 3) confirm the persistent StarHub clients are now LOADED (not just in config.yaml)")
q("echo '## config.yaml persistent entries (source of truth) ##'; grep -c 'StarHub-box-mother' /etc/AdGuardHome/config.yaml; echo '## try control API now that service restarted (open session) ##'; timeout 8 curl -s -o /dev/null -w 'clients-api http=%{http_code}\\n' http://127.0.0.1:3000/control/api/clients 2>/dev/null; timeout 8 curl -s http://127.0.0.1:3000/control/api/clients 2>/dev/null | head -c 400", "confirm clients loaded", 40)

b.close()
print("\nDONE. REVERT: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && /etc/init.d/adguardhome restart")
