"""READ-ONLY: locate mother's StarHub box + get AGH auth so the C exemption targets
the right client. Box is 'definite cable, behind Nokia WiFi Beacon 2 (192.168.8.195)'.
Find its MAC/IP on Beryl and confirm AdGuard is the thing filtering it."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")
    return out

print("### 1) FULL ARP/neighbor table (find a cable set-top MAC not in the known wifi/iot list)")
q("echo '## all neighbors on br-lan ##'; ip -4 neigh show br-lan 2>/dev/null | sort -k5; echo '## also global neighbor (any iface): ##'; ip -4 -o neigh 2>/dev/null | grep -vE 'FAILED|INCOMPLETE' | sort -k5 | head -80", "full neighbor table")

print("\n### 2) which neighbors are CABLE (ethernet) vs wireless? (bridge ports on the Nokia) + recent ARP by age")
q("echo '## switch/bridge port map (who is plugged where) ##'; mcacl show 2>/dev/null | head; swconfig show 2>/dev/null | grep -iE 'port|link' | head -30; echo '## neighbors with last-seen time ##'; ip -4 neigh show 2>/dev/null | awk '{print $1, $NF}' | sort | head -60", "port/link + ARP age")

print("\n### 3) AdGuardHome: full http/auth block + data dir + any stored api token")
q("echo '## AGH http/auth config.yaml block ##'; sed -n '/^http:/,/^[a-z_]*:/p' /etc/AdGuardHome/config.yaml 2>/dev/null | head -25; echo '## data dir listing ##'; ls -la /etc/AdGuardHome/data 2>/dev/null; echo '## look for api token / auth files ##'; find /etc/AdGuardHome -maxdepth 2 -type f 2>/dev/null | head -30; grep -rniE 'api.?token|bearer|auth_token|password' /etc/AdGuardHome/*.yaml 2>/dev/null | head", "AGH auth/token + data dir")

print("\n### 4) AdGuard clients via API - try common GL.iNet auth (router pass / no-auth / token from env)")
q("echo '## try no-auth with -k ##'; curl -sk -m 6 -o /dev/null -w 'http=%{http_code}\\n' http://127.0.0.1:3000/control/api/clients; echo '## try bearer with router admin pass ##'; curl -sk -m 6 -o /dev/null -w 'http=%{http_code}\\n' -H 'Authorization: Bearer __GLPW__' http://127.0.0.1:3000/control/api/clients; echo '## search whole config for a generated token ##'; grep -rniE 'token' /etc/AdGuardHome/config.yaml 2>/dev/null | head; echo '## AGH clients db if present ##'; ls -la /etc/AdGuardHome/data/*.db 2>/dev/null; file /etc/AdGuardHome/data/* 2>/dev/null | head", "AGH client API auth attempts")

print("\n### 5) AdGuard stats/query log: which client IPs actually got filtered (the box will be here)")
q("echo '## stats.db tables ##'; ( command -v sqlite3 >/dev/null && sqlite3 /etc/AdGuardHome/data/stats.db '.tables' 2>/dev/null ) || echo '(no sqlite3 - will dump via strings)'; echo '## string-scan for client IPs in stats/sessions ##'; strings /etc/AdGuardHome/data/stats.db 2>/dev/null | grep -oE '192\\.168\\.8\\.[0-9]+' | sort | uniq -c | sort -rn | head -20; strings /etc/AdGuardHome/data/sessions.db 2>/dev/null | grep -oE '192\\.168\\.8\\.[0-9]+' | sort | uniq -c | sort -rn | head -20", "AGH filtered-client IPs from db")

b.close()
print("\nDONE (read-only box + AGH recon)")

