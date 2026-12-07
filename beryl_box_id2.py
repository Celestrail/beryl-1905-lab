"""READ-ONLY: empirically identify the StarHub box's AdGuard client IP.
(a) scan AGH query log / stats.db for starhubgo/mediacorp/sh-ifs + nearby client IPs
(b) list AGH log files + any auto-learned clients
(c) confirm 192.168.8.195 (Nokia) is the likely parent of the box"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("### 1) AGH log files + recent starhub-domain queries (which client IP hit them?)")
q("echo '## AGH log dir ##'; ls -la /etc/AdGuardHome/log 2>/dev/null; echo '## find any .log ##'; find /etc/AdGuardHome -maxdepth 3 -name '*.log' 2>/dev/null; echo '## grep starhub domains in any AGH log/db (with client IPs) ##'; grep -aiE 'starhubgo|mediacorp|sh-ifs' /etc/AdGuardHome/log/*.log 2>/dev/null | tail -20; echo '--- strings on stats.db for starhub + context ---'; strings /etc/AdGuardHome/data/stats.db 2>/dev/null | grep -iE 'starhubgo|mediacorp|sh-ifs' | head; echo '--- strings for client IPs that co-occur ---'; strings /etc/AdGuardHome/data/stats.db 2>/dev/null | grep -oE '192\\.168\\.8\\.[0-9]+|172\\.17\\.5\\.[0-9]+' | sort | uniq -c | sort -rn | head -25", "AGH query log for StarHub domain -> client IP", 60)

print("\n### 2) is 192.168.8.195 (Nokia) the box's parent? Does the box have its OWN lease/ARP?")
q("echo '## leases mentioning the Nokia or a starhub/set-top name ##'; grep -iE 'nokia|starhub|mediacorp|shbox|set.top' /tmp/dhcp.leases 2>/dev/null || echo 'no name match'; echo '## ARP entries with unknown names (possible box) - list all br-lan neighbors without hostname ##'; ip -4 -o neigh 2>/dev/null | awk '$1 ~ /^192\\.168\\.8/ {print $1, $5, $NF}' | head -60; echo '## DHCP option hostnames (last 60 leases full) ##'; cat /tmp/dhcp.leases 2>/dev/null | awk '{print $3, $4}' | head -60", "Nokia 195 + candidate box leases/ARP")

print("\n### 3) AdGuard auto-learned 'clients' config + whether AGH logs client IP per query")
q("echo '## AGH data dir full ##'; find /etc/AdGuardHome -maxdepth 3 2>/dev/null | head -40; echo '## does AGH write per-client state? ##'; grep -riE 'client' /etc/AdGuardHome/config.yaml 2>/dev/null | head", "AGH data layout + client state")

b.close()
print("\nDONE (read-only box-id recon)")
