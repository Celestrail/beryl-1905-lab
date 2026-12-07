"""GET AdGuard STABLE + LEARN the exact client schema 0.107.73 wants (so the
exemption is applied correctly, not by trial-and-error). No client edits here."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])
    return out

print("### 1) restore known-good + restart + confirm UP on 3053 + serving")
q("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && echo 'known-good restored'; "
  "sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; "
  "/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option|ip6tables|ethernet_ttl' | tail -2; sleep 10; "
  "echo '## pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; "
  "echo '## fatal? (expect empty) ##'; logread -e 40 2>/dev/null | grep -i 'AdGuardHome' | grep -iE 'fatal' | tail -2; "
  "echo '## 3053? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## serving a real DNS query through AGH? (busybox nslookup via 192.168.8.1:3053) ##'; "
  "command -v nslookup >/dev/null 2>&1 && timeout 8 nslookup baidu.com 192.168.8.1 2>/dev/null | tail -6 || echo '(no nslookup; AGH-serving proven by 3053 listener + clean start)'", "restore + confirm serving")

print("\n### 2) LEARN the exact persistent-client schema this build wants (json/yaml tags + the id rule)")
q("echo '## struct field tags (json) around client config ##'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -oE '\"(id|name|description|enabled|disabled|filtering_enabled|parental_enabled|safesearch_enabled|blocked_services_disabled|upstream_mode|upstream_dns|filtering_mode|ip|ip_mask|client_id)\"' | sort | uniq -c | sort -rn; "
  "echo '## the exact error + its neighbours (what id must be) ##'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -iE 'id required|adding client|client.*id|must be (a|an) (client|ip|mac)' | head; "
  "echo '## how AGH validates the id (IP vs MAC) ##'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -iE 'invalid (client )?id|parse .* (ip|cidr|mac)|net.ParseCIDR|net.ParseMAC' | head", "learn client schema", 90)

print("\n### 3) is there a GL.iNet helper/UI that writes persistent clients (so I don't hand-edit)?")
q("echo '## any gl script that appends persistent clients ##'; grep -rliE 'persistent' /etc/init.d /lib /usr/lib 2>/dev/null | grep -iE 'adguard|gl' | head; echo '## does the adguardhome init have a clients hook? ##'; grep -niE 'client|persistent' /etc/init.d/adguardhome | head; echo '## AGH api endpoints available in this build (control api route names) ##'; strings /usr/bin/AdGuardHome 2>/dev/null | grep -oE 'control/api/[a-z/_]+' | sort -u | head -30", "GL client helper / API endpoints", 90)

b.close()
print("\nDONE. AdGuard on known-good; schema learned for the correct exemption edit next.")
