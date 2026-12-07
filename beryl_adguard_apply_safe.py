"""Apply the AdGuard exemption SAFELY (correct schema, auto-revert on failure):
- awk-rewrite the 'persistent: []' block to ONE client: ip 192.168.8.221/32, filtering off
  (durable pinned IP; NOT .195 which the mesh session resolves)
- verify the YAML block looks right BEFORE activating
- restart AGH; if a 'fatal' appears, auto-revert to .bak-mwanc + restart (DNS never left down)
- confirm AGH healthy + answering + client loaded
"""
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

print("### 0) start from the KNOWN-GOOD config (persistent: []), build .new with awk")
q("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml.new 2>/dev/null || cp /etc/AdGuardHome/config.yaml /etc/AdGuardHome/config.yaml.new; "
  "awk '/^  persistent: \\[\\]$/{print \"  persistent:\"; print \"    - ip: \\\"192.168.8.221/32\\\"\"; print \"      name: \\\"StarHub-box-mother\\\"\"; print \"      description: \\\"StarHub STB .221 - no ad-block, fibre egress (C)\\\"\"; print \"      filtering_enabled: false\"; print \"      safesearch_enabled: false\"; next} {print}' /etc/AdGuardHome/config.yaml.new > /etc/AdGuardHome/config.yaml.new2 && mv /etc/AdGuardHome/config.yaml.new2 /etc/AdGuardHome/config.yaml.new && echo 'awk built config.yaml.new' && echo '--- clients block in .new ---' && sed -n '/^clients:/,/^log:/p' /etc/AdGuardHome/config.yaml.new", "build .new with correct ip-key schema")

print("\n### 1) GATE: only activate if the new block is well-formed (has the ip entry, no leaked literal \\n)")
q("if grep -q 'ip: \"192.168.8.221/32\"' /etc/AdGuardHome/config.yaml.new && ! grep -qE 'persistent:.*\\\\n|ip: \"192.168.8.221/32\"\\\\n' /etc/AdGuardHome/config.yaml.new; then cp /etc/AdGuardHome/config.yaml.new /etc/AdGuardHome/config.yaml && echo 'VALID -> activated config.yaml'; else echo 'GATE FAILED - not activating, leaving known-good in place'; fi", "gate check")

print("\n### 2) restart AGH + auto-revert if fatal")
q("MARK=$(date +%s); /etc/init.d/adguardhome restart 2>&1 | grep -viE 'Section|ignoring|unknown option' | tail -2; sleep 9; "
  "if logread -e 60 2>/dev/null | grep -i 'AdGuardHome' | tail -20 | grep -qiE 'fatal|client storage'; then "
  "  echo 'FATAL detected -> auto-reverting to known-good'; cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml; /etc/init.d/adguardhome restart >/dev/null 2>&1; sleep 8; echo 'reverted + restarted'; "
  "else echo 'no fatal - exemption active'; fi; "
  "echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'", "restart with auto-revert")

print("\n### 3) final health: AGH up + DNS answering + client loaded")
q("echo '## AGH pid + clean start? ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print \"pid=\"$1}'; logread -e 40 2>/dev/null | grep -iE 'AdGuardHome' | grep -iE 'starting|version|fatal' | tail -3; "
  "echo '## 3053 listening? ##'; netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'; "
  "echo '## DNS answering through AGH? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; "
  "echo '## persistent client in live config.yaml ##'; grep -c 'StarHub-box-mother' /etc/AdGuardHome/config.yaml", "final health")

b.close()
print("\nDONE. Manual revert if needed: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && /etc/init.d/adguardhome restart")
