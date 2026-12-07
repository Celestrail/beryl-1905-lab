"""AdGuard StarHub-box exemption - SAFE two-stage, protected by the :3053 auto-revert
gate (DNS never left down). Root cause of prior crashes: I supplied an `id` key; this
GL.iNet AGH build assigns id itself, so a persistent client must be identified by
name+ip with NO id field.
  Stage A: no-id persistent client (ip 192.168.8.221/32, all blocking off) -> restart
           -> if 3053 down, auto-revert + go to Stage B
  Stage B (fallback, guaranteed to parse - same list type as the existing user_rules):
           add StarHub/mediacorp/IFS/telemetry domains to user_rules -> restart
           -> gate
.195/Nokia intentionally NOT touched (mesh-session transient)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

def sh(c, t=120):
    rc, out, err = b.run(c, timeout=t)
    return rc, out, err

def up3053():
    _, o, _ = sh("netstat -lun 2>/dev/null | grep -q ':3053' && echo UP || (ss -uln 2>/dev/null | grep -q ':3053' && echo UP || echo DOWN)")
    return "UP" in o

def fatal_recent():
    _, o, _ = sh("logread -e 40 2>/dev/null | grep -i AdGuardHome | grep -iE 'fatal' | tail -2")
    return o.strip()

def read_cfg():
    _, o, _ = sh("cat /etc/AdGuardHome/config.yaml")
    return o

# ---- Stage 0: known-good baseline + confirm serving ----
sh("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml")
sh("/etc/init.d/adguardhome restart >/dev/null 2>&1"); time.sleep(11)
print("### baseline 3053:", up3053(), "| fatal?", ("NONE" if not fatal_recent() else fatal_recent()))

# ---- Stage A: no-id persistent client ----
BLOCK_A = """  persistent:
    - name: "StarHub-box-mother"
      description: "StarHub STB .221 - no ad-block, fibre egress (C)"
      ip: "192.168.8.221/32"
      disabled: false
      enabled: true
      filtering_enabled: false
      safesearch_enabled: false
      blocked_services_disabled: true
      parental_enabled: false"""

def splice(block, tmp_block, tmp_new):
    """here-doc the block (no single quotes) + awk over 'persistent: []' / user_rules []"""
    here = "cat > %s <<'AGH_B_EOF'\n%s\nAGH_B_EOF\n" % (tmp_block, block)
    rc, o, _ = sh(here + "wc -l %s" % tmp_block)
    return o

print("\n### STAGE A: no-id persistent client")
sp = "awk 'NR==FNR{l[++n]=$0;next} /^  persistent: \\[\\]$/{for(i=1;i<=n;i++)print l[i];next} {print}' /tmp/aghA.txt /etc/AdGuardHome/config.yaml > /tmp/aghA_new"
sh("cat > /tmp/aghA.txt <<'AGH_B_EOF'\n" + BLOCK_A + "\nAGH_B_EOF")
rc, o, _ = sh(sp + " && echo '## A new clients block: ##' && sed -n '/^clients:/,/^[a-z]/p' /tmp/aghA_new")
print(o)
rc, gate, _ = sh("grep -q '192.168.8.221/32' /tmp/aghA_new && ! grep -q 'persistent: \\[\\]' /tmp/aghA_new && ! grep -q 'id: \"' /tmp/aghA_new && echo AGATE_OK || echo AGATE_FAIL")
print("Stage A gate:", gate.strip())

activated = False
if "AGATE_OK" in gate:
    sh("cp /tmp/aghA_new /etc/AdGuardHome/config.yaml && echo 'Stage A activated'; /etc/init.d/adguardhome restart >/dev/null 2>&1"); time.sleep(12)
    if up3053():
        print(">>> STAGE A SUCCESS: persistent client active, 3053 UP")
        activated = True
    else:
        print("Stage A crashed AGH (3053 down) -> auto-revert, fall to Stage B")
        sh("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml; /etc/init.d/adguardhome restart >/dev/null 2>&1"); time.sleep(11)
        print("after revert 3053:", up3053())
else:
    print("Stage A gate failed -> skip to Stage B")

# ---- Stage B: user_rules domain whitelist (guaranteed parseable; same list type) ----
if not activated:
    print("\n### STAGE B: user_rules domain whitelist (safe fallback)")
    rules = ("  user_rules:\n"
             "    - '@@||uid.mediacorp.sg^'\n"
             "    - '@@||tv.springserve.com^'\n"
             "    - '@@starhubgo.com^'\n"
             "    - '@@*.mediacorp.sg^'\n"
             "    - '@@sh-ifs.com^'\n"
             "    - '@@||sh-ifs.com^'\n"
             "    - '@@mediacorp.hb-api.omtrdc.net^'\n"
             "    - '@@||omtrdc.net^'\n"
             "    - '@@*.springserve.com^'\n"
             "    - '@@||tv.springserve.com^'\n")
    spb = "awk 'NR==FNR{l[++n]=$0;next} /^user_rules: \\[\\]$/{for(i=1;i<=n;i++)print l[i];next} {print}' /tmp/aghB.txt /etc/AdGuardHome/config.yaml > /tmp/aghB_new"
    # user_rules may be inline '[]' OR already a list; handle the inline-empty case only
    sh("cat > /tmp/aghB.txt <<'AGH_B_EOF'\n" + rules.strip() + "\nAGH_B_EOF")
    rc, o, _ = sh(spb + " && echo '## B new user_rules: ##' && sed -n '/^user_rules:/,/^[a-z]/p' /tmp/aghB_new | head -20")
    print(o)
    gateb, _, _ = sh("grep -q 'starhubgo.com' /tmp/aghB_new && ! grep -q 'user_rules: \\[\\]' /tmp/aghB_new && echo BGATE_OK || echo BGATE_FAIL")
    print("Stage B gate:", gateb.strip())
    if "BGATE_OK" in gateb:
        sh("cp /tmp/aghB_new /etc/AdGuardHome/config.yaml; /etc/init.d/adguardhome restart >/dev/null 2>&1"); time.sleep(12)
        if up3053():
            print(">>> STAGE B SUCCESS: domain whitelist active, 3053 UP (box media/telemetry unblocked)")
            activated = True
        else:
            print("Stage B crashed AGH -> auto-revert to known-good")
            sh("cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml; /etc/init.d/adguardhome restart >/dev/null 2>&1"); time.sleep(11)
            print("after revert 3053:", up3053())
    else:
        print("Stage B gate failed - user_rules not an inline empty list; leaving known-good")

# ---- Final confirm ----
rc, o, _ = sh("echo '## 3053 ##'; (netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'NO 3053'); "
              "echo '## serving? ##'; timeout 10 curl -s -o /dev/null -w 'baidu=%{http_code} ' http://www.baidu.com 2>/dev/null; echo done; "
              "echo '## persistent .221 in live cfg? ##'; grep -c '192.168.8.221/32' /etc/AdGuardHome/config.yaml; "
              "echo '## user_rules starhub present? ##'; grep -c 'starhubgo' /etc/AdGuardHome/config.yaml; "
              "echo '## .195 touched? (expect 0) ##'; grep -c '192.168.8.195' /etc/AdGuardHome/config.yaml; "
              "echo '## recent AGH fatal? (expect none) ##'; logread -e 30 2>/dev/null | grep -i AdGuardHome | grep -i fatal | tail -1 || echo 'none'; "
              "echo '## AGH pid ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep | awk '{print $1}'")
print("\n### FINAL:\n" + o)

b.close()
print("\nDONE. Revert: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && /etc/init.d/adguardhome restart")
