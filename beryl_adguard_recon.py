"""READ-ONLY: read the current AdGuard Home settings + find the mother's StarHub box.
No writes. This gates the C route-policy design."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")
    return out

print("### 1) adguardhome UCI (which IP it listens on, enabled, mode, dns port)")
q("uci show adguardhome 2>/dev/null", "adguardhome UCI")

print("\n### 2) is AdGuardHome running? where is its workdir?")
q("ps w 2>/dev/null | grep -i adguard | grep -v grep; echo '---'; which AdGuardHome adguardhome 2>/dev/null; ls -d /etc/AdGuardHome /opt/AdGuardHome /etc/adguardhome 2>/dev/null", "adguard process + workdir")

print("\n### 3) AdGuard runtime config: filters, allowlist/blocklist, running mode")
for wd in ("/etc/AdGuardHome", "/opt/AdGuardHome", "/etc/adguardhome", "/data/AdGuardHome"):
    out = q("echo '== %s ==' ; ls -la %s 2>/dev/null | head -20 ; echo '--- config.yaml (dns/filters/allowlist section) ---' ; sed -n '1,80p' %s/workers/config.yaml 2>/dev/null ; sed -n '1,40p' %s/config.yaml 2>/dev/null" % (wd, wd, wd, wd), wd+" config", 40)

print("\n### 4) allowlist / blocklists + are there device-specific rules?")
q("for wd in /etc/AdGuardHome /opt/AdGuardHome /etc/adguardhome; do echo \"== $wd ==\"; echo -n 'allowlist: '; cat $wd/workers/allowlist.txt 2>/dev/null || cat $wd/allowlist.txt 2>/dev/null || echo '(none)'; echo -n 'hosts: '; cat $wd/workers/hosts.txt 2>/dev/null || echo '(none)'; echo 'blocklist dirs:'; ls $wd/workers 2>/dev/null | grep -iE 'block|list|filter' ; done", "allow/block lists")

print("\n### 5) DHCP leases -> identify the StarHub box (MAC/hostname) + confirm which are known")
q("cat /tmp/dhcp.leases 2>/dev/null | sort -k4; echo '---'; echo 'look for StarHub/set-top/media boxes:'; grep -iE 'starhub|star-hub|set.top|tv|box|media|roku|firetv|mi.tv' /tmp/dhcp.leases 2>/dev/null || echo 'no obvious starhub lease by name'", "dhcp leases (find starhub box)")

print("\n### 6) which leg does the mother's box egress on today? (need her IP) - dump full lease + route for a few candidates")
q("echo '## global LAN leases (client .2-.254):'; cat /tmp/dhcp.leases 2>/dev/null | awk 'NR>0' | head -60; echo '## how does LAN traffic currently egress (default):'; ip route get 1.1.1.1 2>/dev/null | head -4", "full lease list + default egress")

print("\n### 7) AdGuard 'enabled/disabled per-device' or 'whitelist by client'? (does the UI expose per-IP exclude?)")
q("echo '## adguardhome options (full) ##'; cat /etc/config/adguardhome 2>/dev/null; echo '---'; grep -riE 'whitelist|allowlist|exclude|client|device' /etc/config/adguardhome 2>/dev/null | head", "adguardhome full config file")

b.close()
print("\nDONE (read-only adguard+lease recon)")
