"""Apply the AdGuard exemption CORRECTLY (integer id + ip) with a serving-based
auto-revert. Deterministic file-splice, no awk-escaping. Target = .221/32 only
(durable pin; .195 is the mesh-session transient, left alone)."""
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

print("### 1) restore known-good + confirm serving on 3053 (safe baseline)")
q("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && echo 'known-good restored'; "
  "sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml; "
  "/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option|ip6tables|ethernet_ttl' | tail -1; sleep 10; "
  "echo '## pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; "
  "echo '## 3053? ##'; netstat -lun 2>/dev/null | grep -q ':3053' && echo 'UP on 3053' || echo 'NOT on 3053'; "
  "echo '## serving? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done", "restore + baseline serving")

print("\n### 2) build the CORRECT persistent-client block (id:1 int + ip) and splice it in")
q("# write the exact block lines to a temp file via printf (no escaping issues)\n"
  "{ printf '  persistent:\\n'; printf '    - id: 1\\n'; "
  "printf '      name: \"StarHub-box-mother\"\\n'; "
  "printf '      description: \"StarHub STB .221 - no ad-block, fibre egress (C)\"\\n'; "
  "printf '      ip: \"192.168.8.221/32\"\\n'; "
  "printf '      filtering_enabled: false\\n'; "
  "printf '      safesearch_enabled: false\\n'; "
  "printf '      blocked_services_disabled: false\\n'; "
  "printf '      parental_enabled: false\\n'; } > /tmp/agh_clients_block.txt\n"
  "echo '## block file ##'; cat /tmp/agh_clients_block.txt\n"
  "# splice: replace the single 'persistent: []' line with the block file's contents\n"
  "awk 'NR==FNR{lines[++n]=$0; next} /^  persistent: \\[\\]$/{for(i=1;i<=n;i++)print lines[i]; next} {print}' /tmp/agh_clients_block.txt /etc/AdGuardHome/config.yaml > /etc/AdGuardHome/config.yaml.new\n"
  "echo '## verify the spliced clients block ##'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml.new\n"
  "# GATE: must contain integer id + ip, and must not have leaked literal backslash-n\n"
  "if grep -q 'id: 1' /etc/AdGuardHome/config.yaml.new && grep -q 'ip: \"192.168.8.221/32\"' /etc/AdGuardHome/config.yaml.new && ! grep -qE '\\\\n' /etc/AdGuardHome/config.yaml.new; then cp /etc/AdGuardHome/config.yaml.new /etc/AdGuardHome/config.yaml && echo 'GATE PASS -> activated'; else echo 'GATE FAIL -> NOT activating, known-good stays'; fi", "build + splice correct block")

print("\n### 3) restart + serving-based auto-revert (if not on 3053 after restart, revert)")
q("/etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option|ip6tables|ethernet_ttl' | tail -1; sleep 11; "
  "if netstat -lun 2>/dev/null | grep -q ':3053' || ss -uln 2>/dev/null | grep -q ':3053'; then echo 'AGH UP on 3053 - exemption active'; "
  "else echo 'AGH NOT serving -> AUTO-REVERT to known-good'; cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml; /etc/init.d/adguardhome restart >/dev/null 2>&1; sleep 9; netstat -lun 2>/dev/null | grep -q ':3053' && echo 'reverted + AGH up' || echo 'STILL DOWN - manual attention'; fi; "
  "echo '## final pid + last AGH log (fatal?) ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'; logread -e 40 2>/dev/null | grep -i 'AdGuardHome' | tail -4", "restart with auto-revert")

print("\n### 4) final confirm: serving + box client loaded + DNS answering")
q("echo '## 3053? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## serving? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; "
  "echo '## persistent client count in live config.yaml ##'; grep -c 'StarHub-box-mother' /etc/AdGuardHome/config.yaml; "
  "echo '## confirm .195 was NOT added (should be 0) ##'; grep -c '192.168.8.195' /etc/AdGuardHome/config.yaml || true", "final confirm")

b.close()
print("\nDONE. Manual revert: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && /etc/init.d/adguardhome restart")
