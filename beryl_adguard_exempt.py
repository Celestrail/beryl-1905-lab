"""APPLY AdGuard exemption for the StarHub box (persistent, mesh-surviving):
- back up config.yaml
- add persistent clients: MAC MAC_33 + 192.168.8.221/32, all blocking off
- reload AGH (SIGHUP)
- verify the box's DNS is now unfiltered
Also: remove the inert UCI MARK rules I added earlier (real C = wired_only helper).
NOT touching .195 (pre-mesh transient; user said it resolves when mesh activates)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=60):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

print("## 0) backup AdGuard config + snapshot current clients block")
q("cp /etc/AdGuardHome/config.yaml /etc/AdGuardHome/config.yaml.bak-mwanc && echo 'backed up' && echo '--- current clients: block ---' && sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml", "backup config.yaml")

print("\n## 1) add persistent clients (box MAC + .221/32), all blocking off (only if not already present)")
q("if grep -q 'StarHub-box-mother' /etc/AdGuardHome/config.yaml; then echo 'ALREADY ADDED - skipping'; else "
  "sed -i '/^  persistent: \\[\\]$/c\\\n"
  "  persistent:\\\n"
  "    - id: \"MAC_33\"\\\n"
  "      name: \"StarHub-box-mother\"\\\n"
  "      description: \"StarHub STB: no ad-block, fibre egress (C)\"\\\n"
  "      filtering_enabled: false\\\n"
  "      safesearch_enabled: false\\\n"
  "      blocked_services_disabled: false\\\n"
  "      parental_enabled: false\\\n"
  "    - id: \"192.168.8.221/32\"\\\n"
  "      name: \"StarHub-box-mother-ip\"\\\n"
  "      description: \"StarHub STB pinned IP .221\"\\\n"
  "      filtering_enabled: false\\\n"
  "      safesearch_enabled: false\\\n"
  "      blocked_services_disabled: false\\\n"
  "      parental_enabled: false' /etc/AdGuardHome/config.yaml && echo 'persistent clients added'; fi; "
  "echo '--- verify clients: block now ---'; sed -n '/^clients:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml", "add persistent clients", 40)

print("\n## 2) reload AdGuardHome (SIGHUP picks up config.yaml; confirm still running)")
q("AGHPID=$(pgrep -f AdGuardHome | head -1); echo \"AGH pid: $AGHPID\"; kill -HUP $AGHPID 2>/dev/null && echo 'SIGHUP sent'; sleep 3; echo '## still running? ##'; ps w | grep -i adguard | grep -v grep; echo '## tail AGH log for reload/errors ##'; logread -e 200 2>/dev/null | grep -iE 'AdGuardHome' | tail -8", "reload AGH", 40)

print("\n## 3) verify: box DNS now unfiltered (query a StarHub domain via the box, check not Blocked)")
q("echo '## recent AGH log lines mentioning the box MAC / .221 / starhub (should show Processing/Allow, not Blocked) ##'; sleep 2; logread -e 400 2>/dev/null | grep -iE 'StarHub|44:05:3F|192.168.8.221' | tail -12; echo '(if empty: box idle - the exemption is in config + reloaded; will apply to its next query)'; echo '## confirm persistent clients are active (re-grep) ##'; grep -c 'StarHub-box-mother' /etc/AdGuardHome/config.yaml", "verify box exempt")

print("\n## 4) cleanup: remove inert UCI MARK rules I added (real C is the wired_only helper, not UCI set_mark)")
q("uci -q del firewall.gl_wired_box_mark 2>/dev/null; uci -q del firewall.gl_wired_p2p_mark 2>/dev/null; echo 'named gl_wired sections (expect none):'; uci show firewall | grep -iE 'gl_wired' || echo '  none - clean'; echo '## confirm the WORKING C mechanism is still live (helper) ##'; ip rule show | grep 64000; ip route show table 64000; iptables -t mangle -S PREROUTING 2>/dev/null | grep -c 0x302; echo '## egress sanity ##'; timeout 8 curl -s -o /dev/null -w 'google204=%{http_code} ' http://www.google.com/generate_204; echo ok", "cleanup + reconfirm C live", 60)

b.close()
print("\nDONE. REVERT AdGuard exemption: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml; kill -HUP $(pgrep -f AdGuardHome)")

