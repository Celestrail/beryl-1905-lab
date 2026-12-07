"""READ-ONLY: (1) firewall section layout to pinpoint empty garbage sections to delete;
(2) AdGuard per-client blocking storage + reload mechanism, so the box exemption is
correct. No writes."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=45):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:200])

print("### FIREWALL: which sections are empty garbage (my first apply)")
q("echo '## config rule/redirect headers with line# (spot empty ones = next line also config) ##'; grep -nE '^config ' /etc/config/firewall | tail -30", "firewall section headers")
q("echo '## empty config sections (header followed immediately by another header): ##'; awk '{if($0~/^config /){if(prev~/^config /) print \"EMPTY section near line \" pn \": \" pl; } pl=$0; pn=NR} END{}' /etc/config/firewall; echo '## total @rule instances + their name (empty = no name): ##'; for i in $(seq 0 105); do nm=$(uci -q get \"firewall.@rule[$i].name\" 2>/dev/null); echo \"@rule[$i] target=$(uci -q get firewall.@rule[$i].target 2>/dev/null) name=$nm\"; done | tail -12", "empty sections detection")

print("\n### ADGUARD: per-client blocking storage + reload path")
q("echo '## full clients: block in config.yaml ##'; sed -n '/^clients:/,/^[a-z_]*:$/p' /etc/AdGuardHome/config.yaml; echo '## is there a separate client-config store? ##'; ls -la /etc/AdGuardHome/ /etc/AdGuardHome/data 2>/dev/null | grep -iE 'client|config'; echo '## AGH filtering block (blocking_enabled/safesearch defaults) ##'; sed -n '/^filtering:/,/^[a-z_]*:$/p' /etc/AdGuardHome/config.yaml", "AdGuard clients + filtering schema")
q("echo '## how is AGH reloaded? (init script) ##'; ls /etc/init.d/ | grep -iE 'adguard|cloud'; echo '---'; grep -nE 'AdGuardHome|reload|restart|kill|start|stop' /etc/init.d/*adguard* /etc/init.d/gl-cloud 2>/dev/null | head -20; echo '## AGH SIGHUP supported? (reload config.yaml without restart) ##'; ps w | grep -i adguard | grep -v grep; kill -l 15 2>/dev/null; echo '(SIGHUP=15: AGH reloads config.yaml on SIGHUP)'", "AGH reload mechanism")

b.close()
print("\nDONE (read-only cleanup + adguard schema)")
